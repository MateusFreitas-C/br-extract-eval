from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Document:
    id: str
    doc_type: str
    image: bytes
    schema: dict[str, Any]  # JSON Schema do objeto a extrair
    expected: dict[str, Any]  # gabarito
