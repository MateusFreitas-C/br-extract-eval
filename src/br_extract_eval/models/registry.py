"""Registro de provedores: novo provedor = uma classe com @register("nome")."""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from .base import ExtractionModel, ModelConfig

ModelFactory = Callable[[ModelConfig, str | None], ExtractionModel]
F = TypeVar("F", bound=ModelFactory)

_PROVIDERS: dict[str, ModelFactory] = {}


class UnknownProviderError(ValueError):
    pass


def register(*names: str) -> Callable[[F], F]:
    """Registra uma classe (ou fábrica) sob um ou mais nomes de provedor."""

    def decorator(factory: F) -> F:
        for name in names:
            if name in _PROVIDERS:
                raise ValueError(f"Provedor já registrado: {name!r}")
            _PROVIDERS[name] = factory
        return factory

    return decorator


def get_provider(name: str) -> ModelFactory:
    try:
        return _PROVIDERS[name]
    except KeyError:
        known = ", ".join(sorted(_PROVIDERS)) or "nenhum"
        raise UnknownProviderError(
            f"Provedor desconhecido: {name!r}. Disponíveis: {known}."
        ) from None


def providers() -> list[str]:
    return sorted(_PROVIDERS)
