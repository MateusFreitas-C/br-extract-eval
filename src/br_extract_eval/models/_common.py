"""Utilidades compartilhadas pelos provedores."""

from __future__ import annotations

import base64
import json
import re
from collections.abc import Sequence
from typing import Any

_MAGIC = [
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"GIF8", "image/gif"),
    (b"RIFF", "image/webp"),
]


class ParseError(ValueError):
    """O modelo não devolveu um objeto JSON."""


def image_mime(image: bytes) -> str:
    for magic, mime in _MAGIC:
        if image.startswith(magic):
            return mime
    return "image/png"


def data_url(image: bytes) -> str:
    return f"data:{image_mime(image)};base64,{base64.b64encode(image).decode()}"


def as_pages(images: bytes | Sequence[bytes]) -> list[bytes]:
    """Uma imagem ou uma sequência de páginas, sempre como lista."""
    if isinstance(images, bytes | bytearray):
        return [bytes(images)]
    pages = list(images)
    if not pages:
        raise ValueError("Documento sem páginas.")
    return pages


def image_parts(images: bytes | Sequence[bytes]) -> list[dict[str, Any]]:
    """Partes `image_url` no formato de chat da OpenAI, uma por página."""
    return [{"type": "image_url", "image_url": {"url": data_url(p)}} for p in as_pages(images)]


_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)
# Número com zero à esquerda fora de aspas ("serie": 001), que o JSON não aceita.
# Strings entram na alternativa para o número dentro delas ficar intacto.
_LEADING_ZERO = re.compile(r'"(?:[^"\\]|\\.)*"|(?<![\w.])(-?0\d+(?:\.\d+)?)(?![\w.])')


def _quote_leading_zeros(text: str) -> str:
    return _LEADING_ZERO.sub(lambda m: f'"{m.group(1)}"' if m.group(1) else m.group(0), text)


def _loads_object(text: str) -> dict[str, Any] | None:
    for attempt in (text, _quote_leading_zeros(text)):
        try:
            value = json.loads(attempt)
        except json.JSONDecodeError:
            continue
        return value if isinstance(value, dict) else None
    return None


def parse_json(text: str | None) -> dict[str, Any]:
    """Extrai o objeto JSON da resposta, tolerando cercas ```json e texto em volta.

    Números com zero à esquerda (`001`), que alguns modelos escrevem em série e número da
    nota, viram texto (`"001"`) para não perder a resposta inteira.
    """
    if not text:
        raise ParseError("Resposta vazia.")
    candidates = [text.strip()]
    if m := _FENCE.search(text):
        candidates.append(m.group(1).strip())
    if (i := text.find("{")) != -1 and (j := text.rfind("}")) > i:
        candidates.append(text[i : j + 1])
    for c in candidates:
        if (value := _loads_object(c)) is not None:
            return value
    raise ParseError(f"Resposta não é um objeto JSON: {text[:200]!r}")
