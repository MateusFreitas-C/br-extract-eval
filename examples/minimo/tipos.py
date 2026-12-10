"""Tipo de campo próprio: placa de veículo, no padrão antigo (ABC-1234) ou Mercosul (ABC1D23).

O `dataset.toml` carrega este arquivo em `plugins`. A placa antiga é convertida para o padrão
Mercosul (o segundo dígito vira letra: 0=A, 1=B, ... 9=J) antes de comparar, então ABC-1234 e
ABC1C34 são a mesma placa.
"""

import re

from br_extract_eval.comparators import Kind, register_kind

_OLD = re.compile(r"[A-Z]{3}\d{4}")
_MERCOSUL = re.compile(r"[A-Z]{3}\d[A-Z]\d{2}")


def normalize(value: object) -> str:
    s = re.sub(r"[^0-9A-Za-z]", "", str(value)).upper()
    if _OLD.fullmatch(s):
        s = s[:4] + "ABCDEFGHIJ"[int(s[4])] + s[5:]
    return s


def equals(gold: object, pred: object) -> bool:
    g = normalize(gold)
    return bool(_MERCOSUL.fullmatch(g)) and g == normalize(pred)


def diagnose(gold: object, pred: object) -> str | None:
    return None if _MERCOSUL.fullmatch(normalize(pred)) else "tipo_invalido"


register_kind("placa", Kind(equals, diagnose), override=True)
