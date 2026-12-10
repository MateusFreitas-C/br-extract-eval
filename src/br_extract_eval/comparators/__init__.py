"""Comparadores de campos brasileiros: normalizam antes de comparar.

``compare(kind, gold, pred)`` devolve um ``FieldResult`` com o desfecho do campo:

- ``CORRETO``: valores iguais depois da normalização, ou os dois vazios;
- ``OMITIDO``: o gabarito tem valor e a saída veio vazia;
- ``INVENTADO``: o gabarito é vazio e a saída trouxe um valor;
- ``ERRADO``: os dois têm valor e não batem.

``detail`` diz o tipo de acerto ou de erro: ``so_formato`` (só passou graças à normalização),
``parcial`` (``conjunto`` com parte dos itens certa),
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


def token_similarity(a: object, b: object) -> float:
    """Coeficiente de Dice entre os conjuntos de palavras normalizadas (ordem não importa)."""
    ta, tb = set(normalize_text(a).split()), set(normalize_text(b).split())
    if not ta and not tb:
        return 1.0
    return 2 * len(ta & tb) / (len(ta) + len(tb))


def _texto(
    gold: object, pred: object, threshold: float = 1.0, similaridade: str = "sequencia"
) -> bool:
    """``similaridade``: ``sequencia`` (padrão, caractere a caractere) ou ``tokens`` (palavras em
    qualquer ordem, para textos longos com redação variável)."""
    if similaridade == "tokens":
        return token_similarity(gold, pred) >= threshold
    if similaridade != "sequencia":
        raise ValueError(f"similaridade desconhecida: {similaridade!r} (sequencia | tokens)")
    g, p = normalize_text(gold), normalize_text(pred)
    if threshold >= 1.0:
        return g == p
    return SequenceMatcher(None, g, p).ratio() >= threshold


def canonical_value(value: object, sinonimos: dict[str, list[str]] | None) -> str:
    """Texto normalizado; se for uma das variações de ``sinonimos``, vira o valor canônico."""
    n = normalize_text(value)
    for canon, variants in (sinonimos or {}).items():
        if n == normalize_text(canon) or any(n == normalize_text(v) for v in variants):
            return normalize_text(canon)
    return n


def _enum(gold: object, pred: object, sinonimos: dict[str, list[str]] | None = None) -> bool:
    """Sem ``sinonimos``, só ignora maiúsculas. Com eles (mesmo vazio), ignora também acento e
    pontuação e troca cada variação pelo valor canônico: ``{"nfce": ["cupom fiscal"]}``."""
    if sinonimos is None:
        return str(gold).strip().casefold() == str(pred).strip().casefold()
    return canonical_value(gold, sinonimos) == canonical_value(pred, sinonimos)


_DEFAULT_SEP = (",", ";")


def conjunto_items(
    value: object, sep: str | list[str] | tuple[str, ...] = _DEFAULT_SEP, sinonimos=None
) -> set[str]:
    """Itens de um valor com vários elementos ("dinheiro, cartão" ou uma lista JSON)."""
    if isinstance(value, list | tuple | set):
        parts = [str(v) for v in value]
    else:
        seps = [sep] if isinstance(sep, str) else list(sep)
        parts = re.split("|".join(map(re.escape, seps)), str(value))
    return {c for c in (canonical_value(x, sinonimos) for x in parts) if c}


def _conjunto(gold: object, pred: object, sep=_DEFAULT_SEP, sinonimos=None) -> bool:
    g = conjunto_items(gold, sep, sinonimos)
    return bool(g) and g == conjunto_items(pred, sep, sinonimos)


def _diag_conjunto(gold: object, pred: object, sep=_DEFAULT_SEP, sinonimos=None) -> str | None:
    g, p = conjunto_items(gold, sep, sinonimos), conjunto_items(pred, sep, sinonimos)
    return "parcial" if g & p else None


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
    """``equals(gold, pred, **params)`` decide o acerto. ``diagnose(gold, pred)`` explica o erro;
    com ``diagnose_params``, recebe também os ``params`` do campo."""

    equals: Callable[..., bool]
    diagnose: Callable[..., str | None] | None = None
    diagnose_params: bool = False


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
    "conjunto": Kind(_conjunto, _diag_conjunto, diagnose_params=True),
}


# Chamados depois de cada register_kind (o adaptador do ExtractBench registra a métrica br_<tipo>).
_ON_REGISTER: list[Callable[[], object]] = []


def register_kind(name: str, kind: Kind, *, override: bool = False) -> None:
    """Registra um tipo de campo novo (ex.: placa de veículo, CEP)."""
    if name in KINDS and not override:
        raise ValueError(f"tipo '{name}' já registrado")
    KINDS[name] = kind
    for hook in _ON_REGISTER:
        hook()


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
    if k.diagnose is None:
        detail = None
    else:
        detail = k.diagnose(gold, pred, **params) if k.diagnose_params else k.diagnose(gold, pred)
    return FieldResult(Outcome.ERRADO, kind, detail)


__all__ = [
    "KINDS",
    "FieldResult",
    "Kind",
    "Outcome",
    "canonical_value",
    "compare",
    "conjunto_items",
    "is_empty",
    "normalize_text",
    "register_kind",
    "token_similarity",
]
