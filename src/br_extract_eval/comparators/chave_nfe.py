"""Chave de acesso de NF-e/NFC-e: 44 dígitos com dígito verificador módulo 11.

Layout: cUF(2) AAMM(4) CNPJ(14) modelo(2) série(3) número(9) tpEmis(1) código(8) DV(1).
"""

from __future__ import annotations

from dataclasses import dataclass

from ._digits import only_digits


@dataclass(frozen=True)
class Chave:
    uf: str
    aamm: str
    cnpj: str
    modelo: str
    serie: int
    numero: int


def normalize(value: object) -> str:
    return only_digits(value)


def dv(first43: str) -> int:
    pesos = [2, 3, 4, 5, 6, 7, 8, 9]
    s = sum(int(c) * pesos[i % 8] for i, c in enumerate(reversed(first43)))
    r = s % 11
    return 0 if r < 2 else 11 - r


def is_valid(value: object) -> bool:
    d = normalize(value)
    return len(d) == 44 and dv(d[:43]) == int(d[43])


def parse(value: object) -> Chave | None:
    d = normalize(value)
    if len(d) != 44:
        return None
    return Chave(
        uf=d[0:2],
        aamm=d[2:6],
        cnpj=d[6:20],
        modelo=d[20:22],
        serie=int(d[22:25]),
        numero=int(d[25:34]),
    )


def equals(expected: object, predicted: object) -> bool:
    e, p = normalize(expected), normalize(predicted)
    return len(e) == 44 and e == p
