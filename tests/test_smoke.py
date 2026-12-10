import pytest

import br_extract_eval
from br_extract_eval.cli import main


def test_version():
    assert br_extract_eval.__version__


def test_cli_help(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    for cmd in ("models", "check", "run", "report", "regress", "rank"):
        assert cmd in out


def test_cli_models_lists_example(capsys):
    assert main(["models", "--config", "models.example.toml"]) == 0
    out = capsys.readouterr().out
    assert "qwen-hf\thuggingface" in out
    assert "gemini\tgemini" in out
