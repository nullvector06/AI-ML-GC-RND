import subprocess
import sys

from kelp_teaser.tools import pdf_parser


def test_parse_pdf_without_api_key_returns_empty(monkeypatch, tmp_path):
    monkeypatch.setattr(pdf_parser, "LLAMA_CLOUD_API_KEY", None)
    assert pdf_parser.parse_pdf(tmp_path / "missing.pdf") == ""


def test_importing_the_graph_does_not_load_llama_parse():
    code = "import sys, kelp_teaser.graph.build_graph; print('llama_parse' in sys.modules)"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "False"
