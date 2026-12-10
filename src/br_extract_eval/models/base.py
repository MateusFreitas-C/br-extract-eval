"""Interface comum a todos os modelos de extração, independente de provedor."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


@dataclass(frozen=True)
class Price:
    """Preço em dólares por milhão de tokens, com a data em que foi conferido."""

    input: float
    output: float
    date: str | None = None

    def cost(self, input_tokens: int | None, output_tokens: int | None) -> float | None:
        if input_tokens is None or output_tokens is None:
            return None
        return (input_tokens * self.input + output_tokens * self.output) / 1_000_000


@dataclass(frozen=True)
class ModelConfig:
    """Um bloco de `models.toml` já validado."""

    name: str
    provider: str
    model: str
    api_key_env: str | None = None
    base_url: str | None = None
    price: Price | None = None
    options: dict[str, Any] = field(default_factory=dict)


@dataclass
class ExtractionResult:
    """Saída de uma chamada de extração, com o que a avaliação precisa medir."""

    output: dict[str, Any]
    latency_s: float
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: float | None = None
    raw: Any = None


@runtime_checkable
class ExtractionModel(Protocol):
    """Qualquer modelo que recebe as páginas de um documento e devolve JSON no schema.

    ``images`` é uma imagem (bytes) ou uma sequência de páginas, na ordem do documento.
    """

    name: str

    def extract(
        self, images: bytes | Sequence[bytes], schema: dict[str, Any], prompt: str
    ) -> ExtractionResult: ...
