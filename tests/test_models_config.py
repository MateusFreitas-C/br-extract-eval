from pathlib import Path

import pytest

from br_extract_eval.models import (
    ConfigError,
    ExtractionModel,
    MissingApiKeyError,
    UnknownProviderError,
    build_model,
    load_configs,
    load_model,
    providers,
)
from br_extract_eval.models.config import _parse

EXAMPLE = Path(__file__).parent.parent / "models.example.toml"


def write(tmp_path, text):
    p = tmp_path / "models.toml"
    p.write_text(text, encoding="utf-8")
    return p


def test_example_file_parses():
    configs = load_configs(EXAMPLE)
    assert set(configs) == {"qwen-hf", "qwen-hf-235b", "gemma-hf", "qwen-local", "gpt", "gemini"}
    assert configs["gpt"].price.cost(1_000_000, 1_000_000) == pytest.approx(2.0)
    assert configs["qwen-local"].base_url.startswith("http://localhost")


def test_builtin_providers_registered():
    build_model(_parse("x", {"provider": "local", "model": "m"}))  # força o registro
    assert {"openai", "local", "huggingface", "gemini"} <= set(providers())


@pytest.mark.parametrize("provider", ["openai", "huggingface", "gemini"])
def test_build_each_provider(monkeypatch, provider):
    monkeypatch.setenv("SOME_KEY", "secret")
    model = build_model(
        _parse("m", {"provider": provider, "model": "x", "api_key_env": "SOME_KEY"})
    )
    assert isinstance(model, ExtractionModel)
    assert model.name == "m"


def test_local_needs_no_key(tmp_path):
    p = write(tmp_path, '[models.l]\nprovider="local"\nmodel="q"\nbase_url="http://h/v1"\n')
    assert load_model("l", p).name == "l"


def test_missing_key(tmp_path, monkeypatch):
    monkeypatch.delenv("NOPE_KEY", raising=False)
    p = write(tmp_path, '[models.g]\nprovider="openai"\nmodel="x"\napi_key_env="NOPE_KEY"\n')
    with pytest.raises(MissingApiKeyError, match="NOPE_KEY"):
        load_model("g", p)


def test_unknown_provider(tmp_path):
    p = write(tmp_path, '[models.z]\nprovider="zzz"\nmodel="x"\n')
    with pytest.raises(UnknownProviderError, match="zzz"):
        load_model("z", p)


def test_unknown_model_name(tmp_path):
    p = write(tmp_path, '[models.a]\nprovider="local"\nmodel="x"\n')
    with pytest.raises(ConfigError, match="'b'"):
        load_model("b", p)


@pytest.mark.parametrize(
    "text",
    [
        "",
        '[models.a]\nmodel="x"\n',
        '[models.a]\nprovider="local"\nmodel="x"\nprice_per_mtok={input=1}\n',
    ],
)
def test_invalid_config(tmp_path, text):
    with pytest.raises(ConfigError):
        load_configs(write(tmp_path, text))


def test_extra_options_kept():
    cfg = _parse("a", {"provider": "local", "model": "x", "temperature": 0})
    assert cfg.options == {"temperature": 0}
