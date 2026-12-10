from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .canonical import FieldSpec


class Pages(tuple):
    """Páginas de um documento (bytes de imagem, na ordem), com o total do arquivo original.

    ``total`` é maior que ``len(pages)`` quando ``max_paginas`` cortou o documento.
    """

    total: int

    def __new__(cls, pages: Iterable[bytes], total: int | None = None) -> Pages:
        obj = super().__new__(cls, pages)
        obj.total = len(obj) if total is None else total
        return obj

    @property
    def truncated(self) -> bool:
        return self.total > len(self)


PageSource = bytes | tuple[bytes, ...] | Callable[[], tuple[bytes, ...]]


@dataclass(frozen=True, eq=False)
class Document:
    """Um documento a extrair.

    ``source`` são as páginas: uma imagem, uma tupla de imagens ou uma função que as devolve (o
    PDF só é renderizado quando o modelo vai ser chamado). ``fields`` diz o nome canônico e o tipo
    de cada campo; quando falta, vale a tabela de ``canonical.CANONICAL``. ``ignored`` são os
    campos que o gabarito marcou como incertos neste documento: ficam fora da conta.
    """

    id: str
    doc_type: str
    source: PageSource
    schema: dict[str, Any]  # JSON Schema do objeto a extrair
    expected: dict[str, Any]  # gabarito
    fields: dict[str, FieldSpec] | None = None
    ignored: frozenset[str] = field(default_factory=frozenset)

    @property
    def pages(self) -> Pages:
        src = self.source() if callable(self.source) else self.source
        if isinstance(src, Pages):
            return src
        return Pages([src] if isinstance(src, bytes) else src)

    @property
    def image(self) -> bytes:
        """Primeira página."""
        return self.pages[0]
