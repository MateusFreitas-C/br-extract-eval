"""Leitura de `models.toml` e criação do modelo pelo nome."""

from __future__ import annotations

import os
import tomllib
from pathlib import Path
from typing import Any

from .base import ExtractionModel, ModelConfig, Price
from .registry import get_provider

_KNOWN_KEYS = {"provider", "model", "api_key_env", "base_url", "price_per_mtok", "price_date"}


class ConfigError(ValueError):
    pass


class MissingApiKeyError(ConfigError):
    pass


def load_configs(path: str | Path) -> dict[str, ModelConfig]:
    """Lê o TOML e devolve {nome: ModelConfig}."""
    with open(path, "rb") as f:
        data = tomllib.load(f)
    models = data.get("models")
    if not isinstance(models, dict) or not models:
        raise ConfigError(f"{path}: nenhuma seção [models.<nome>] encontrada.")
    return {name: _parse(name, block) for name, block in models.items()}


def _parse(name: str, block: dict[str, Any]) -> ModelConfig:
    for key in ("provider", "model"):
        if not isinstance(block.get(key), str) or not block[key]:
            raise ConfigError(f"Modelo {name!r}: campo obrigatório {key!r} ausente.")
    price = None
    if (p := block.get("price_per_mtok")) is not None:
        try:
            price = Price(
                input=float(p["input"]),
                output=float(p["output"]),
                date=str(block["price_date"]) if "price_date" in block else None,
            )
        except (KeyError, TypeError, ValueError) as e:
            raise ConfigError(
                f"Modelo {name!r}: price_per_mtok precisa de 'input' e 'output' numéricos."
            ) from e
    return ModelConfig(
        name=name,
        provider=block["provider"],
        model=block["model"],
        api_key_env=block.get("api_key_env"),
        base_url=block.get("base_url"),
        price=price,
        options={k: v for k, v in block.items() if k not in _KNOWN_KEYS},
    )


def resolve_api_key(config: ModelConfig) -> str | None:
    """Lê a chave da variável de ambiente indicada; erro claro se faltar."""
    if config.api_key_env is None:
        return None
    key = os.environ.get(config.api_key_env)
    if not key:
        raise MissingApiKeyError(
            f"Modelo {config.name!r}: defina a variável de ambiente {config.api_key_env}."
        )
    return key


def build_model(config: ModelConfig) -> ExtractionModel:
    from . import _builtin  # noqa: F401  (registra os provedores embutidos)

    factory = get_provider(config.provider)
    return factory(config, resolve_api_key(config))


def load_model(name: str, path: str | Path = "models.toml") -> ExtractionModel:
    configs = load_configs(path)
    if name not in configs:
        raise ConfigError(f"Modelo {name!r} não está em {path}. Disponíveis: {', '.join(configs)}.")
    return build_model(configs[name])
