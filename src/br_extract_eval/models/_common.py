"""Utilidades compartilhadas pelos provedores."""

from __future__ import annotations

import base64
import json
import re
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


_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


def parse_json(text: str | None) -> dict[str, Any]:
    """Extrai o objeto JSON da resposta, tolerando cercas ```json e texto em volta."""
    if not text:
        raise ParseError("Resposta vazia.")
    candidates = [text.strip()]
    if m := _FENCE.search(text):
        candidates.append(m.group(1).strip())
    if (i := text.find("{")) != -1 and (j := text.rfind("}")) > i:
        candidates.append(text[i : j + 1])
    for c in candidates:
        try:
            value = json.loads(c)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    raise ParseError(f"Resposta não é um objeto JSON: {text[:200]!r}")
