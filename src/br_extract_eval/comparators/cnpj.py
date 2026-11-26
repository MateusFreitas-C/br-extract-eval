"""CNPJ: remove máscara, valida dígitos verificadores, compara os 14 dígitos."""

from __future__ import annotations

from ._digits import only_digits

_W1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
_W2 = [6, *_W1]


def normalize(value: object) -> str:
    return only_digits(value)


def _dv(digits: str, weights: list[int]) -> int:
    r = sum(int(c) * w for c, w in zip(digits, weights, strict=True)) % 11
    return 0 if r < 2 else 11 - r


def is_valid(value: object) -> bool:
    d = normalize(value)
    if len(d) != 14 or d == d[0] * 14:
        return False
    return _dv(d[:12], _W1) == int(d[12]) and _dv(d[:13], _W2) == int(d[13])


def equals(expected: object, predicted: object) -> bool:
    e, p = normalize(expected), normalize(predicted)
    return len(e) == 14 and e == p
