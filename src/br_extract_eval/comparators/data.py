"""Datas: aceita dd/mm/aaaa e variações (dd-mm-aa, por extenso), compara como date."""

from __future__ import annotations


def normalize(value: str) -> str:
    raise NotImplementedError


def equals(expected: str, predicted: str) -> bool:
    raise NotImplementedError
