"""Coerção por campo antes da avaliação.

O ExtractBench valida o tipo de cada valor contra o schema e, se um só valor não bate, aborta o
documento inteiro (``ValueError``). Na semana 1 isso descartou 35% da amostra: ``"35,00"`` em campo
``number`` ou ``null`` em campo ``string``. Aqui cada valor é convertido ao tipo do schema antes da
chamada; o que não converte vira ``None`` e é registrado como problema **daquele campo**.

``prepare_schema`` marca todo campo como ``nullable``, sem criar o ramo ``anyOf`` que o
ExtractBench gera para ``["string", "null"]`` (cuja métrica padrão chama um LLM).
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any, Literal

from .comparators import moeda

Side = Literal["gold", "pred"]

_TRUE = {"true", "sim", "s", "yes", "y", "1"}
_FALSE = {"false", "nao", "não", "n", "no", "0"}


@dataclass(frozen=True)
class CoercionIssue:
    path: str
    side: Side
    value: Any
    expected: str


def schema_type(spec: dict[str, Any]) -> str | None:
    t = spec.get("type")
    if isinstance(t, list):
        non_null = [x for x in t if x != "null"]
        return non_null[0] if len(non_null) == 1 else None
    if t is None and "properties" in spec:
        return "object"
    return t


def prepare_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Cópia do schema com tipo único e ``nullable: true`` em todo nó abaixo da raiz."""
    out = copy.deepcopy(schema)

    def visit(node: dict[str, Any], root: bool) -> None:
        t = schema_type(node)
        if isinstance(node.get("type"), list) and t is not None:
            node["type"] = t
        if not root:
            node["nullable"] = True
        for child in (node.get("properties") or {}).values():
            visit(child, False)
        if isinstance(node.get("items"), dict):
            visit(node["items"], False)

    visit(out, True)
    return out


def _metric_ids(spec: dict[str, Any]) -> set[str]:
    cfg = spec.get("evaluation_config")
    if not isinstance(cfg, dict):
        return set()
    return {m.get("metric_id") for m in cfg.get("metrics") or [] if isinstance(m, dict)}


def _number(value: Any, *, quantidade: bool = False) -> float | None:
    """Texto lido como valor em reais ('1.234' = 1234) ou como quantidade ('1.000' = 1)."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    d = moeda.parse_quantidade(value) if quantidade else moeda.parse(value)
    return float(d) if d is not None else None


def _integer(value: Any) -> int | None:
    n = _number(value)
    if n is None or float(n) != int(n):
        return None
    return int(n)


def _boolean(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    s = str(value).strip().lower()
    return True if s in _TRUE else False if s in _FALSE else None


def coerce_value(
    spec: dict[str, Any], value: Any, *, path: str, side: Side, issues: list[CoercionIssue]
) -> Any:
    if value is None:
        return None
    t = schema_type(spec)
    out: Any
    if t == "string":
        if isinstance(value, (dict, list)):
            out = None
        else:
            out = value if isinstance(value, str) else str(value)
    elif t == "number":
        out = _number(value, quantidade="br_quantidade" in _metric_ids(spec))
    elif t == "integer":
        out = _integer(value)
    elif t == "boolean":
        out = _boolean(value)
    elif t == "object":
        if not isinstance(value, dict):
            out = None
        else:
            out = dict(value)
            for key, child in (spec.get("properties") or {}).items():
                if key in out:
                    p = f"{path}.{key}" if path else key
                    out[key] = coerce_value(child, out[key], path=p, side=side, issues=issues)
    elif t == "array":
        item_spec = spec.get("items") if isinstance(spec.get("items"), dict) else {}
        if not isinstance(value, list):
            out = None
        else:
            out = [
                coerce_value(item_spec, v, path=f"{path}[{i}]", side=side, issues=issues)
                for i, v in enumerate(value)
            ]
    else:
        return value
    if out is None:
        issues.append(CoercionIssue(path=path, side=side, value=value, expected=t))
    return out


def coerce_document(
    schema: dict[str, Any], gold: dict[str, Any], pred: dict[str, Any] | None
) -> tuple[dict[str, Any], dict[str, Any], list[CoercionIssue]]:
    """Gabarito e saída convertidos ao tipo do schema, mais a lista de valores que não converteram.

    Uma saída que não é um objeto JSON (``None``, lista, texto) vira ``{}``: todos os campos
    contam como omitidos, e o documento ainda entra na avaliação.
    """
    issues: list[CoercionIssue] = []
    if not isinstance(pred, dict):
        if pred is not None:
            issues.append(CoercionIssue(path="", side="pred", value=pred, expected="object"))
        pred = {}
    g = coerce_value(schema, gold, path="", side="gold", issues=issues)
    p = coerce_value(schema, pred, path="", side="pred", issues=issues)
    return g, p, issues
