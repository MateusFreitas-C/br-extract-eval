"""Valores em reais: interpreta 'R$ 1.234,56', compara como Decimal com tolerância."""

from __future__ import annotations


def normalize(value: str) -> str:
    raise NotImplementedError


def equals(expected: str, predicted: str) -> bool:
    raise NotImplementedError
