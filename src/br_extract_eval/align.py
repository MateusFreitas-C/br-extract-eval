"""Alinhamento de listas (ex.: itens de nota) antes da pontuação (semana 2).

Distingue item omitido, item inventado e item com campos errados.
"""

from __future__ import annotations

from typing import Any


def align(expected: list[dict[str, Any]], predicted: list[dict[str, Any]]) -> list[tuple]:
    raise NotImplementedError
