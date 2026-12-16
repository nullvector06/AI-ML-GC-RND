import os

from kelp_teaser import config
from kelp_teaser.tools.llm import estimate_cost_usd


def test_repo_root_resolves_to_directory_containing_pyproject():
    assert (config.REPO_ROOT / "pyproject.toml").exists()


def test_default_paths_are_under_repo_root():
    assert config.PROMPTS_DIR == config.REPO_ROOT / "prompts"
    assert config.DATA_INPUTS_DIR == config.REPO_ROOT / "data" / "inputs"
    assert config.DATA_OUTPUTS_DIR == config.REPO_ROOT / "data" / "outputs"


def test_models_default_but_can_be_overridden_from_env():
    assert config.MODEL_FAST == os.getenv("KELP_MODEL_FAST", config.DEFAULT_MODEL_FAST)
    assert config.MODEL_SMART == os.getenv("KELP_MODEL_SMART", config.DEFAULT_MODEL_SMART)


def test_default_models_are_priced_so_cost_guardrails_work():
    for model in (config.DEFAULT_MODEL_FAST, config.DEFAULT_MODEL_SMART):
        assert estimate_cost_usd(model, 1_000_000, 1_000_000) > 0, model


def test_cost_guardrails_are_sane():
    assert 0 < config.COST_SOFT_WARNING < config.COST_HARD_ABORT
