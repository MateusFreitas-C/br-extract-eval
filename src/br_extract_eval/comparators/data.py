"""Datas: aceita AAAA-MM-DD, dd/mm/aaaa, dd/mm/aa, ddmmaaaa e datas por extenso; compara como date.

Ano com 2 dígitos: 00–49 vira 20xx e 50–99 vira 19xx. Oito dígitos sem separador são lidos
primeiro como ddmmaaaa (como no Brasil, com ano entre 1900 e 2099) e, se não formarem data
válida, como aaaammdd.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime

MESES = {
    "jan": 1, "janeiro": 1, "fev": 2, "fevereiro": 2, "mar": 3, "marco": 3,
    "abr": 4, "abril": 4, "mai": 5, "maio": 5, "jun": 6, "junho": 6,
    "jul": 7, "julho": 7, "ago": 8, "agosto": 8, "set": 9, "setembro": 9,
    "out": 10, "outubro": 10, "nov": 11, "novembro": 11, "dez": 12, "dezembro": 12,
}  # fmt: skip

_ISO = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[t ].*)?")  # texto já em minúsculas
_YMD = re.compile(r"(\d{4})[/.](\d{1,2})[/.](\d{1,2})")
_DMY = re.compile(r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4}|\d{2})")
_DIGITS8 = re.compile(r"\d{8}")
_EXTENSO = re.compile(r"(\d{1,2})[\s/.\-]*(?:de\s+)?([a-z]+)\.?[\s/.\-]*(?:de\s+)?(\d{4}|\d{2})")


def _year(y: str) -> int:
    n = int(y)
    if len(y) == 2:
        return 2000 + n if n < 50 else 1900 + n
    return n


def _make(y: int, m: int, d: int) -> date | None:
    try:
        return date(y, m, d)
    except ValueError:
        return None


def parse(value: object) -> date | None:
    """Interpreta a data; None se vazia, ambígua demais ou inválida (ex.: 31/02)."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if value is None or isinstance(value, (bool, int, float)):
        return None
    s = unicodedata.normalize("NFKD", str(value)).encode("ascii", "ignore").decode()
    s = s.strip().lower()
    if m := _ISO.fullmatch(s):
        return _make(int(m[1]), int(m[2]), int(m[3]))
    if m := _YMD.fullmatch(s):
        return _make(int(m[1]), int(m[2]), int(m[3]))
    if m := _DMY.fullmatch(s):
        return _make(_year(m[3]), int(m[2]), int(m[1]))
    if _DIGITS8.fullmatch(s):
        dmy = _make(int(s[4:]), int(s[2:4]), int(s[:2])) if 1900 <= int(s[4:]) <= 2099 else None
        return dmy or _make(int(s[:4]), int(s[4:6]), int(s[6:]))
    if (m := _EXTENSO.fullmatch(s)) and m[2] in MESES:
        return _make(_year(m[3]), MESES[m[2]], int(m[1]))
    return None


def normalize(value: object) -> str:
    """Data em ISO (AAAA-MM-DD), ou "" se não for uma data."""
    d = parse(value)
    return d.isoformat() if d else ""


def equals(expected: object, predicted: object) -> bool:
    e = parse(expected)
    return e is not None and e == parse(predicted)


def swapped_day_month(expected: object, predicted: object) -> bool:
    """True se a saída é a data certa com dia e mês trocados (erro de leitura, não de formato)."""
    e, p = parse(expected), parse(predicted)
    return (
        e is not None
        and p is not None
        and e != p
        and (e.year, e.day, e.month) == (p.year, p.month, p.day)
    )
