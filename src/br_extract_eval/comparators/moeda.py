"""Valores em reais e quantidades: interpreta 'R$ 1.234,56', compara como Decimal com tolerância.

Regras de leitura de texto:
- com vírgula e ponto, o separador que vem por último é o decimal ('1.234,56' e '1,234.56');
- só vírgula: é decimal ('1234,56', '1,0000'); várias vírgulas são milhar ('1,234,567');
- só pontos, mais de um: milhar ('1.234.567');
- um ponto com 3 dígitos depois ('1.234') é ambíguo. Em valores é milhar (1234), porque é assim
  que o real se escreve; em quantidades é decimal (1), porque NF-e imprime quantidade com 3 ou 4
  casas ('1.000' = uma unidade). Use ``parse_quantidade`` para quantidades.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

TOLERANCIA_MOEDA = Decimal("0.01")
TOLERANCIA_QUANTIDADE = Decimal("0.001")

_SIMBOLOS = re.compile(r"(?i)r\$|brl|reais|\s")
_NUMERO = re.compile(r"[-+]?[\d.,]*\d[\d.,]*")


def parse(value: object, *, dot3_is_thousands: bool = True) -> Decimal | None:
    """Converte para Decimal; None se vazio ou não numérico."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, Decimal)):
        return Decimal(value)
    if isinstance(value, float):
        return Decimal(repr(value))
    s = _SIMBOLOS.sub("", str(value))
    if not _NUMERO.fullmatch(s):
        return None
    if "," in s and "." in s:
        dec = "," if s.rfind(",") > s.rfind(".") else "."
        thousands = "." if dec == "," else ","
        s = s.replace(thousands, "").replace(dec, ".")
    elif "," in s:
        s = s.replace(",", "") if s.count(",") > 1 else s.replace(",", ".")
    elif s.count(".") > 1:
        s = s.replace(".", "")
    elif "." in s and dot3_is_thousands and len(s.split(".")[1]) == 3:
        s = s.replace(".", "")
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def parse_quantidade(value: object) -> Decimal | None:
    return parse(value, dot3_is_thousands=False)


def normalize(value: object) -> str:
    """Valor com 2 casas e ponto decimal ('1234.56'), ou "" se não for número."""
    d = parse(value)
    return f"{d:.2f}" if d is not None else ""


def equals(expected: object, predicted: object, tol: Decimal | float = TOLERANCIA_MOEDA) -> bool:
    e, p = parse(expected), parse(predicted)
    return e is not None and p is not None and abs(e - p) <= Decimal(str(tol))


def equals_quantidade(
    expected: object, predicted: object, tol: Decimal | float = TOLERANCIA_QUANTIDADE
) -> bool:
    e, p = parse_quantidade(expected), parse_quantidade(predicted)
    return e is not None and p is not None and abs(e - p) <= Decimal(str(tol))
