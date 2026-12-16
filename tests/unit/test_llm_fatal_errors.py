"""Errors that retrying cannot fix must stop the run at once, with a clear message,
instead of being retried and then silently replaced by an agent's fallback."""

from pathlib import Path

import pytest
from google.genai import errors as genai_errors
from pydantic import BaseModel

import kelp_teaser.tools.llm as llm
from kelp_teaser import cli
from kelp_teaser.agents.sector_classifier import run as run_classifier
from kelp_teaser.graph.state import GraphState


def _client_error(code: int, status: str, message: str, reason: str = "") -> genai_errors.ClientError:
    details = [{"reason": reason}] if reason else []
    return genai_errors.ClientError(
        code, {"error": {"code": code, "status": status, "message": message, "details": details}}
    )


class _FakeClient:
    """Stands in for genai.Client; raises `error` (or returns `text`) on every call."""

    def __init__(self, error: Exception | None = None, text: str = "ok"):
        self.calls = 0
        self._error = error
        self._text = text
        self.models = self

    def generate_content(self, **_kwargs):
        self.calls += 1
        if self._error is not None:
            raise self._error
        return type("Resp", (), {"text": self._text, "usage_metadata": None})()


@pytest.fixture
def no_sleep(monkeypatch):
    sleeps: list[float] = []
    monkeypatch.setattr(llm.time, "sleep", sleeps.append)
    return sleeps


def _use_client(monkeypatch, client: _FakeClient) -> None:
    monkeypatch.setattr(llm, "_get_client", lambda: client)


def test_invalid_api_key_fails_on_first_attempt_with_clear_message(monkeypatch, no_sleep):
    client = _FakeClient(_client_error(400, "INVALID_ARGUMENT", "API key not valid.", "API_KEY_INVALID"))
    _use_client(monkeypatch, client)
    with pytest.raises(llm.LLMFatalError, match="GEMINI_API_KEY"):
        llm.complete_text("gemini-2.5-flash", "hi")
    assert client.calls == 1
    assert no_sleep == []


def test_unknown_model_is_fatal(monkeypatch, no_sleep):
    client = _FakeClient(_client_error(404, "NOT_FOUND", "models/gemini-9 is not found."))
    _use_client(monkeypatch, client)
    with pytest.raises(llm.LLMFatalError, match="model not found"):
        llm.complete_text("gemini-9", "hi")
    assert client.calls == 1


def test_rate_limit_is_still_retried(monkeypatch, no_sleep):
    client = _FakeClient(_client_error(429, "RESOURCE_EXHAUSTED", "Quota exceeded."))
    _use_client(monkeypatch, client)
    with pytest.raises(RuntimeError) as excinfo:
        llm.complete_text("gemini-2.5-flash", "hi")
    assert not isinstance(excinfo.value, llm.LLMFatalError)
    assert client.calls == llm.LLM_MAX_ATTEMPTS


def test_missing_api_key_is_fatal(monkeypatch, no_sleep):
    monkeypatch.setattr(llm, "_client", None)
    monkeypatch.setattr(llm, "GEMINI_API_KEY", None)
    with pytest.raises(llm.LLMFatalError, match="not set"):
        llm.complete_text("gemini-2.5-flash", "hi")
    assert no_sleep == []


def test_cost_hard_abort_is_not_retried(monkeypatch, no_sleep):
    client = _FakeClient(text="ok")
    _use_client(monkeypatch, client)
    monkeypatch.setattr(llm, "COST_HARD_ABORT", -1.0)  # any call exceeds the budget
    with pytest.raises(llm.CostExceeded):
        llm.complete_text("gemini-2.5-flash", "hi", tracker=llm.CostTracker())
    assert client.calls == 1


class _Thing(BaseModel):
    value: str


def test_complete_json_does_not_retry_fatal_errors(monkeypatch):
    calls = []

    def fatal(*_args, **_kwargs):
        calls.append(1)
        raise llm.LLMFatalError("bad key")

    monkeypatch.setattr(llm, "complete_text", fatal)
    with pytest.raises(llm.LLMFatalError):
        llm.complete_json("gemini-2.5-flash", "hi", _Thing)
    assert len(calls) == 1


def test_agent_fallback_does_not_hide_fatal_errors(monkeypatch):
    """SectorClassifier falls back to 'Other' on ordinary failures, but a bad key must stop the run."""

    def fatal(*_args, **_kwargs):
        raise llm.LLMFatalError("bad key")

    monkeypatch.setattr(llm, "complete_json", fatal)
    state = GraphState(company_name="Acme", input_path=Path("."), run_id="r1", planner_brief="brief")
    with pytest.raises(llm.LLMFatalError):
        run_classifier(state)


def test_cli_prints_one_clear_line_and_exits_1(monkeypatch, tmp_path, capsys):
    def fatal(**_kwargs):
        raise llm.LLMFatalError("Gemini rejected the request. Check GEMINI_API_KEY in your .env.")

    monkeypatch.setattr(cli, "run_pipeline", fatal)
    assert cli.main(["run", str(tmp_path)]) == 1
    err = capsys.readouterr().err
    assert err.strip() == "Error: Gemini rejected the request. Check GEMINI_API_KEY in your .env."
