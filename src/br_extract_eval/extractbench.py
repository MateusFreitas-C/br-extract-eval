"""Adaptador do ExtractBench: comparadores brasileiros como métricas, coerção e listas sem LLM.

    pip install "br-extract-eval[extractbench]"

Ao importar este módulo, as métricas abaixo entram no ``global_metric_registry`` do ExtractBench:

- ``br_<tipo>`` para cada tipo de ``comparators.KINDS`` (``br_cpf``, ``br_cnpj``, ``br_chave_nfe``,
  ``br_data``, ``br_moeda``, ``br_quantidade``, ``br_inteiro``, ``br_identificador``,
  ``br_texto``, ``br_enum``, ``br_conjunto``). Tipos registrados depois com ``register_kind``
  ganham a métrica na hora. O ``details`` traz o desfecho (correto, errado, omitido, inventado)
  e o diagnóstico;
- ``br_lista``: alinhamento determinístico de itens (``align``) com precisão, revocação e F1 por
  item inteiro. Substitui o ``array_llm``, que manda as duas listas para um LLM.

``evaluate(schema, gold, pred)`` aplica a coerção, roda o ExtractBench e devolve um
``DocEvaluation``. Todo uso do ExtractBench fica neste módulo: se a API dele mudar, só ele muda.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any

try:
    from extract_bench.evaluation import (
        AsyncEvaluationConfig,
        MetricResult,
        StructuredEvaluator,
        StructuredEvaluatorConfig,
        global_metric_registry,
    )
    from extract_bench.evaluation.schema_value_instantiator import MISSING
except ImportError as e:  # pragma: no cover - depende do extra instalado
    raise ImportError(
        "o adaptador precisa do ExtractBench: pip install 'br-extract-eval[extractbench]'"
    ) from e

from .align import align, item_scores
from .coerce import CoercionIssue, coerce_document, prepare_schema
from .comparators import _ON_REGISTER, KINDS, FieldResult, Outcome, compare, is_empty

NUMERIC_KINDS = {"moeda", "quantidade"}
LIST_METRIC_ID = "br_lista"


def _value(v: Any) -> Any:
    return None if v is MISSING else v


def _params(config: Any) -> dict[str, Any]:
    return dict(config.params or {}) if config is not None else {}


@dataclass(frozen=True, slots=True)
class BrFieldMetric:
    metric_id: str
    kind: str
    recurse_into_children: bool = True

    async def evaluate(self, node: Any, config: Any = None) -> MetricResult:
        g, p = _value(node.get_gold_value()), _value(node.get_extracted_value())
        r = compare(self.kind, g, p, **_params(config))
        return MetricResult(
            metric_id=self.metric_id,
            score=1.0 if r.ok else 0.0,
            passed=r.ok,
            details={
                "outcome": r.outcome.value,
                "kind": r.kind,
                "detail": r.detail,
                "gold": g,
                "extracted": p,
            },  # fmt: skip
        )


@dataclass(frozen=True, slots=True)
class BrListMetric:
    """Parâmetros: ``keys`` (campo -> tipo, usados no pareamento), ``text_key``, ``threshold``,
    ``fields`` (campo -> tipo, pontuados nos pares; padrão: ``keys``), ``required`` (campos que
    precisam estar certos para o item contar; padrão: todos de ``fields``), ``item_kind`` (para
    listas de valores simples) e ``pass_threshold`` (F1 mínimo para ``passed``; padrão 1,0).
    """

    metric_id: str = LIST_METRIC_ID
    recurse_into_children: bool = False

    async def evaluate(self, node: Any, config: Any = None) -> MetricResult:
        params = _params(config)
        g = _value(node.get_gold_value()) or []
        p = _value(node.get_extracted_value()) or []
        if item_kind := params.get("item_kind"):
            g, p = [{"v": x} for x in g], [{"v": x} for x in p]
            keys = fields = {"v": item_kind}
        else:
            keys = params.get("keys") or {}
            fields = params.get("fields") or keys
        g = [x if isinstance(x, dict) else {} for x in g]
        p = [x if isinstance(x, dict) else {} for x in p]
        al = align(
            g, p, keys=keys, text_key=params.get("text_key"),
            threshold=params.get("threshold", 0.6),
        )  # fmt: skip
        sc = item_scores(g, p, al, fields=fields, required=params.get("required"))
        score = sc.f1 if (g or p) else 1.0
        return MetricResult(
            metric_id=self.metric_id,
            score=score,
            passed=score >= params.get("pass_threshold", 1.0),
            details={
                "precision": sc.precision,
                "recall": sc.recall,
                "f1": sc.f1,
                "n_expected": sc.n_expected,
                "n_predicted": sc.n_predicted,
                "correct": sc.correct,
                "per_field": sc.per_field,
                "pairs": al.pairs,
                "omitted": al.omitted,
                "invented": al.invented,
            },  # fmt: skip
        )


def register() -> tuple[str, ...]:
    """Registra (ou re-registra) as métricas ``br_*``; ``register_kind`` já chama de novo."""
    ids = []
    for kind in KINDS:
        ids.append(
            global_metric_registry.register_metric(
                lambda k=kind: BrFieldMetric(f"br_{k}", k), override=True
            )
        )
    ids.append(global_metric_registry.register_metric(BrListMetric, override=True))
    return tuple(ids)


register()
_ON_REGISTER.append(register)


# --- montagem de schema -------------------------------------------------------


def metric(kind: str, **params: Any) -> dict[str, Any]:
    """``evaluation_config`` com a métrica ``br_<kind>``."""
    m: dict[str, Any] = {"metric_id": f"br_{kind}"}
    if params:
        m["params"] = params
    return {"metrics": [m]}


def field_schema(kind: str, **params: Any) -> dict[str, Any]:
    t = "number" if kind in NUMERIC_KINDS else "string"
    return {"type": t, "evaluation_config": metric(kind, **params)}


def list_schema(
    fields: dict[str, str],
    *,
    keys: dict[str, str],
    text_key: str | None = None,
    threshold: float = 0.6,
    required: list[str] | None = None,
) -> dict[str, Any]:
    """Schema de lista de objetos avaliada com ``br_lista``."""
    params: dict[str, Any] = {"keys": keys, "fields": fields, "threshold": threshold}
    if text_key is not None:
        params["text_key"] = text_key
    if required is not None:
        params["required"] = required
    return {
        "type": "array",
        "items": {
            "type": "object",
            # A métrica de cada campo não roda (br_lista não desce nos filhos), mas diz à
            # coerção como ler o texto: '1.000' é 1 em quantidade e 1000 em moeda.
            "properties": {f: field_schema(k) for f, k in fields.items()},
        },
        "evaluation_config": {"metrics": [{"metric_id": LIST_METRIC_ID, "params": params}]},
    }


def schema_from_kinds(fields: dict[str, str | dict[str, Any]]) -> dict[str, Any]:
    """Schema do ExtractBench a partir de ``campo -> tipo`` (ou de um schema pronto)."""
    props = {f: field_schema(k) if isinstance(k, str) else k for f, k in fields.items()}
    return {"type": "object", "properties": props}


# --- avaliação ------------------------------------------------------------------


@dataclass
class DocEvaluation:
    fields: dict[str, FieldResult] = field(default_factory=dict)
    lists: dict[str, dict[str, Any]] = field(default_factory=dict)
    issues: list[CoercionIssue] = field(default_factory=list)

    @property
    def n_correct(self) -> int:
        return sum(r.ok for r in self.fields.values())


def _clean_path(path: str) -> str:
    parts = [p for p in path.split(".") if p not in ("$", "properties", "")]
    return ".".join(parts)


def _generic_result(mr: MetricResult) -> FieldResult:
    """Desfecho para métricas que não são ``br_*`` (ex.: ``string_exact``)."""
    d = mr.details or {}
    reason = str(d.get("reason", ""))
    if mr.passed:
        return FieldResult(Outcome.CORRETO, mr.metric_id)
    if reason.startswith("extracted_"):
        return FieldResult(Outcome.OMITIDO, mr.metric_id)
    if reason.startswith("gold_"):
        return FieldResult(Outcome.INVENTADO, mr.metric_id)
    detail = "erro_metrica" if "error" in d else None
    return FieldResult(Outcome.ERRADO, mr.metric_id, detail)


async def evaluate_async(
    schema: dict[str, Any], gold: dict[str, Any], pred: dict[str, Any] | None
) -> DocEvaluation:
    g, p, issues = coerce_document(schema, gold, pred)
    # Métricas determinísticas: uma tentativa basta (n_max_retries conta tentativas).
    evaluator = StructuredEvaluator(
        StructuredEvaluatorConfig(metrics=[], async_config=AsyncEvaluationConfig(n_max_retries=1))
    )
    res = await evaluator.evaluate_async(prepare_schema(schema), g, p)
    out = DocEvaluation(issues=issues)
    for path, metrics in res["results"].items():
        name = _clean_path(path)
        if not name:
            continue
        for mr in metrics.values():
            if mr.metric_id == LIST_METRIC_ID:
                out.lists[name] = dict(mr.details or {}, score=mr.score, passed=mr.passed)
            elif mr.details and "outcome" in mr.details:
                d = mr.details
                out.fields[name] = FieldResult(Outcome(d["outcome"]), d["kind"], d["detail"])
            else:
                out.fields[name] = _generic_result(mr)
    for issue in issues:
        r = out.fields.get(issue.path)
        if issue.side == "pred" and r is not None and r.outcome is Outcome.OMITIDO:
            out.fields[issue.path] = FieldResult(Outcome.ERRADO, r.kind, "tipo_invalido")
    _mark_swapped(out, g if isinstance(g, dict) else {}, p)
    return out


def _mark_swapped(out: DocEvaluation, gold: dict[str, Any], pred: dict[str, Any]) -> None:
    """Campo errado cujo valor é o gabarito de outro campo do mesmo tipo: ``campo_trocado``.

    Ex.: data de expedição no lugar da data de nascimento. É erro de estrutura, não de leitura.
    Só olha campos do primeiro nível do documento.
    """
    top = {n: r for n, r in out.fields.items() if "." not in n and r.kind in KINDS}
    for name, r in top.items():
        if r.outcome is not Outcome.ERRADO:
            continue
        for other, o in top.items():
            if other == name or o.kind != r.kind or is_empty(gold.get(other)):
                continue
            if compare(r.kind, gold.get(other), pred.get(name)).ok:
                out.fields[name] = FieldResult(Outcome.ERRADO, r.kind, "campo_trocado")
                break


def evaluate(
    schema: dict[str, Any], gold: dict[str, Any], pred: dict[str, Any] | None
) -> DocEvaluation:
    """Avalia um documento. Nunca aborta por tipo: o problema fica no campo."""
    return asyncio.run(evaluate_async(schema, gold, pred))
