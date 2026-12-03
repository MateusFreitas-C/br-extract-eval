"""Comparadores de campos brasileiros: normalizam antes de comparar.

``compare(kind, gold, pred)`` devolve um ``FieldResult`` com o desfecho do campo:

- ``CORRETO``: valores iguais depois da normalização, ou os dois vazios;
- ``OMITIDO``: o gabarito tem valor e a saída veio vazia;
- ``INVENTADO``: o gabarito é vazio e a saída trouxe um valor;
- ``ERRADO``: os dois têm valor e não batem.

``detail`` diz o tipo de acerto ou de erro: ``so_formato`` (só passou graças à normalização),
``dv_invalido`` (CPF, CNPJ ou chave com dígito verificador errado: erro de leitura detectável sem
gabarito), ``dia_mes_trocados``, ``tipo_invalido`` (valor que não se lê como o tipo do campo).
O adaptador do ExtractBench acrescenta ``campo_trocado`` (o valor é o de outro campo do mesmo
tipo: erro de estrutura, não de leitura).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from difflib import SequenceMatcher
from enum import StrEnum
from typing import Any

from . import chave_nfe, cnpj, cpf, data, moeda, nif
from ._digits import only_digits


class Outcome(StrEnum):
    CORRETO = "correto"
    ERRADO = "errado"
    OMITIDO = "omitido"
    INVENTADO = "inventado"


@dataclass(frozen=True)
class FieldResult:
    outcome: Outcome
    kind: str
    detail: str | None = None

    @property
    def ok(self) -> bool:
        return self.outcome is Outcome.CORRETO


_NULL_WORDS = {"", "null", "none"}


def is_empty(value: object) -> bool:
    """None, texto em branco, ou 'null'/'none' escrito como texto (alguns modelos fazem isso)."""
    return value is None or (isinstance(value, str) and value.strip().lower() in _NULL_WORDS)


def normalize_text(value: object) -> str:
    """Sem acento, sem pontuação, minúsculas e espaços simples."""
    s = unicodedata.normalize("NFKD", str(value)).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", re.sub(r"[^\w ]", " ", s)).strip().lower()


def _texto(gold: object, pred: object, threshold: float = 1.0) -> bool:
    g, p = normalize_text(gold), normalize_text(pred)
    if threshold >= 1.0:
        return g == p
    return SequenceMatcher(None, g, p).ratio() >= threshold


def _enum(gold: object, pred: object) -> bool:
    return str(gold).strip().casefold() == str(pred).strip().casefold()


def _inteiro_value(value: object) -> int | None:
    d = only_digits(value)
    return int(d) if d else None


def _inteiro(gold: object, pred: object) -> bool:
    g = _inteiro_value(gold)
    return g is not None and g == _inteiro_value(pred)


def _identificador_value(value: object) -> str:
    return re.sub(r"[^0-9A-Za-z]", "", str(value)).upper()


def _identificador(gold: object, pred: object) -> bool:
    g = _identificador_value(gold)
    return bool(g) and g == _identificador_value(pred)


def _cpf_cnpj(gold: object, pred: object) -> bool:
    g = only_digits(gold)
    return len(g) in (11, 14) and g == only_digits(pred)


def _cpf_cnpj_valid(value: object) -> bool:
    return cpf.is_valid(value) if len(only_digits(value)) == 11 else cnpj.is_valid(value)


def _diag_dv(validator: Callable[[object], bool]) -> Callable[[object, object], str | None]:
    return lambda _gold, pred: None if validator(pred) else "dv_invalido"


def _diag_data(gold: object, pred: object) -> str | None:
    if data.parse(pred) is None:
        return "tipo_invalido"
    return "dia_mes_trocados" if data.swapped_day_month(gold, pred) else None


def _diag_parse(parser: Callable[[object], Any]) -> Callable[[object, object], str | None]:
    return lambda _gold, pred: "tipo_invalido" if parser(pred) is None else None


@dataclass(frozen=True)
class Kind:
    equals: Callable[..., bool]
    diagnose: Callable[[object, object], str | None] | None = None


KINDS: dict[str, Kind] = {
    "cpf": Kind(cpf.equals, _diag_dv(cpf.is_valid)),
    "cnpj": Kind(cnpj.equals, _diag_dv(cnpj.is_valid)),
    "cpf_cnpj": Kind(_cpf_cnpj, _diag_dv(_cpf_cnpj_valid)),
    "chave_nfe": Kind(chave_nfe.equals, _diag_dv(chave_nfe.is_valid)),
    "nif": Kind(nif.equals, _diag_dv(nif.is_valid)),
    "data": Kind(data.equals, _diag_data),
    "moeda": Kind(moeda.equals, _diag_parse(moeda.parse)),
    "quantidade": Kind(moeda.equals_quantidade, _diag_parse(moeda.parse_quantidade)),
    "inteiro": Kind(_inteiro, _diag_parse(_inteiro_value)),
    "identificador": Kind(_identificador),
    "texto": Kind(_texto),
    "enum": Kind(_enum),
}


def register_kind(name: str, kind: Kind, *, override: bool = False) -> None:
    """Registra um tipo de campo novo (ex.: placa de veículo, CEP)."""
    if name in KINDS and not override:
        raise ValueError(f"tipo '{name}' já registrado")
    KINDS[name] = kind


def compare(kind: str, gold: object, pred: object, **params: Any) -> FieldResult:
    """Compara um campo. ``params`` vai para o comparador (ex.: ``tol``, ``threshold``)."""
    try:
        k = KINDS[kind]
    except KeyError:
        raise ValueError(f"tipo de campo desconhecido: '{kind}' (tipos: {sorted(KINDS)})") from None
    g_empty, p_empty = is_empty(gold), is_empty(pred)
    if g_empty and p_empty:
        return FieldResult(Outcome.CORRETO, kind)
    if p_empty:
        return FieldResult(Outcome.OMITIDO, kind)
    if g_empty:
        return FieldResult(Outcome.INVENTADO, kind)
    if k.equals(gold, pred, **params):
        literal = str(gold).strip() == str(pred).strip()
        return FieldResult(Outcome.CORRETO, kind, None if literal else "so_formato")
    detail = k.diagnose(gold, pred) if k.diagnose else None
    return FieldResult(Outcome.ERRADO, kind, detail)


__all__ = [
    "KINDS",
    "FieldResult",
    "Kind",
    "Outcome",
    "compare",
    "is_empty",
    "normalize_text",
    "register_kind",
]
