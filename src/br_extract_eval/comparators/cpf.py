"""CPF: remove máscara, valida dígitos verificadores, compara os 11 dígitos."""

from __future__ import annotations

from ._digits import only_digits


def normalize(value: object) -> str:
    return only_digits(value)


def is_valid(value: object) -> bool:
    d = normalize(value)
    if len(d) != 11 or d == d[0] * 11:
        return False
    for n in (9, 10):
        s = sum(int(d[i]) * (n + 1 - i) for i in range(n))
        if int(d[n]) != (s * 10 % 11) % 10:
            return False
    return True


def equals(expected: object, predicted: object) -> bool:
    e, p = normalize(expected), normalize(predicted)
    return len(e) == 11 and e == p
