"""NIF português (faturas do br-doc-extraction): 9 dígitos, prefixo PT opcional, DV mód. 11."""

from __future__ import annotations

from ._digits import only_digits


def normalize(value: object) -> str:
    return only_digits(value)


def is_valid(value: object) -> bool:
    d = normalize(value)
    if len(d) != 9:
        return False
    r = sum(int(d[i]) * (9 - i) for i in range(8)) % 11
    return int(d[8]) == (0 if r < 2 else 11 - r)


def equals(expected: object, predicted: object) -> bool:
    e, p = normalize(expected), normalize(predicted)
    return len(e) == 9 and e == p
