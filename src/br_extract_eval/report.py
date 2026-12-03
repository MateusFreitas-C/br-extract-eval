"""Relatório por campo e por tipo de documento, com custo, latência e IC por bootstrap.

Entrada: um diretório gravado por `runner.run`. O gabarito é relido do dataset (com as correções
revisadas, se houver), os campos passam para o nome canônico do tipo e cada documento é avaliado
com as métricas brasileiras (`extractbench.evaluate`).

Os erros são separados em duas classes, porque pedem correções diferentes:
- leitura: o modelo achou o campo e leu errado (dígito trocado, DV inválido, dia e mês trocados);
- estrutura: o campo ficou vazio, foi inventado, veio do campo vizinho, veio num tipo que não
  converte, ou o documento inteiro ficou sem resposta.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .comparators import FieldResult, Outcome
from .stats import bootstrap_ci, percentile

READING_DETAILS = {None, "dv_invalido", "dia_mes_trocados"}
NO_RESPONSE = "sem_resposta"
REPORT_JSON = "report.json"
REPORT_MD = "report.md"


def error_class(r: FieldResult) -> str | None:
    """'leitura', 'estrutura' ou None (campo correto)."""
    if r.ok:
        return None
    if r.outcome is Outcome.ERRADO and r.detail in READING_DETAILS:
        return "leitura"
    return "estrutura"


# --- avaliação de um run -------------------------------------------------------------------


def _evaluate_docs(docs, records) -> list[dict[str, Any]]:
    from .datasets.canonical import canonicalize
    from .extractbench import evaluate, field_schema

    rows = []
    for doc in docs:
        rec = records.get(doc.id)
        pred = rec.get("output") if rec else None
        cn = canonicalize(doc.doc_type, doc.schema["properties"], doc.expected, pred)
        schema = {
            "type": "object",
            "properties": {n: field_schema(s.kind, **s.params) for n, s in cn.specs.items()},
        }
        ev = evaluate(schema, cn.gold, cn.pred)
        fields = {}
        for name in cn.specs:
            r = ev.fields[name]
            if cn.pred is None and r.outcome is Outcome.OMITIDO:
                r = FieldResult(Outcome.OMITIDO, r.kind, NO_RESPONSE)
            fields[name] = r
        rows.append({"id": doc.id, "type": doc.doc_type, "fields": fields, "record": rec})
    return rows


def _rate(c: int, t: int) -> float | None:
    return c / t if t else None


def _summary(rows, *, n_boot: int, seed: int, stratify: bool) -> dict[str, Any]:
    per_doc = [(sum(r.ok for r in row["fields"].values()), len(row["fields"])) for row in rows]
    ok, total = sum(c for c, _ in per_doc), sum(t for _, t in per_doc)
    strata = [row["type"] for row in rows] if stratify else None
    lo, hi = bootstrap_ci(per_doc, strata=strata, n_boot=n_boot, seed=seed)
    outcomes = Counter()
    classes = Counter()
    so_formato = 0
    for row in rows:
        for r in row["fields"].values():
            outcomes[r.outcome.value] += 1
            if (cls := error_class(r)) is not None:
                classes[cls] += 1
            so_formato += r.ok and r.detail == "so_formato"
    return {
        "n_docs": len(rows),
        "n_fields": total,
        "correct": ok,
        "accuracy": _rate(ok, total),
        "ci95": [lo, hi],
        "docs_all_correct": sum(c == t for c, t in per_doc),
        "outcomes": dict(outcomes),
        "errors": {"leitura": classes["leitura"], "estrutura": classes["estrutura"]},
        "correct_format_only": so_formato,
    }


def _field_table(rows, *, n_boot: int, seed: int) -> dict[str, Any]:
    by_field: dict[str, list[FieldResult]] = defaultdict(list)
    for row in rows:
        for name, r in row["fields"].items():
            by_field[name].append(r)
    out = {}
    for name in sorted(by_field, key=lambda n: (-len(by_field[n]), n)):
        rs = by_field[name]
        ok = sum(r.ok for r in rs)
        lo, hi = bootstrap_ci([(int(r.ok), 1) for r in rs], n_boot=n_boot, seed=seed)
        details = Counter(f"{r.outcome.value}:{r.detail}" for r in rs if r.detail)
        out[name] = {
            "kind": rs[0].kind,
            "n": len(rs),
            "correct": ok,
            "accuracy": ok / len(rs),
            "ci95": [lo, hi],
            "outcomes": dict(Counter(r.outcome.value for r in rs)),
            "details": dict(sorted(details.items())),
            "errors": dict(Counter(c for r in rs if (c := error_class(r)))),
        }
    return out


def _cost(records: list[dict[str, Any]], manifest: dict[str, Any]) -> dict[str, Any]:
    ok = [r for r in records if not r.get("error") and r.get("latency_s") is not None]
    lat = [r["latency_s"] for r in ok]
    tin = [r["input_tokens"] for r in ok if r.get("input_tokens") is not None]
    tout = [r["output_tokens"] for r in ok if r.get("output_tokens") is not None]
    costs = [r["cost_usd"] for r in ok if r.get("cost_usd") is not None]
    model = manifest.get("model", {})
    days = sorted({r["started_at"][:10] for r in records if r.get("started_at")})
    return {
        "n_calls": len(records),
        "n_errors": sum(bool(r.get("error")) for r in records),
        "measured_on": days,
        "latency_s": (
            {
                "p50": percentile(lat, 0.5),
                "p95": percentile(lat, 0.95),
                "max": max(lat),
                "mean": sum(lat) / len(lat),
            }
            if lat
            else None
        ),
        "tokens_mean": {
            "input": sum(tin) / len(tin) if tin else None,
            "output": sum(tout) / len(tout) if tout else None,
        },
        # Custo só existe se o models.toml tinha preço; sem preço, fica None ("n/d").
        "cost_usd": (
            {
                "per_doc_mean": sum(costs) / len(costs),
                "total": sum(costs),
                "per_1000_docs": 1000 * sum(costs) / len(costs),
                "price_per_mtok": model.get("price_per_mtok"),
                "price_date": model.get("price_date"),
            }
            if costs and len(costs) == len(ok)
            else None
        ),
    }


def build_report(
    run_dir: Path,
    *,
    corrections: Path | None = None,
    data_dir: Path | None = None,
    n_boot: int = 1000,
    seed: int = 20261202,
) -> dict[str, Any]:
    """Relatório de um run, só com agregados e desfechos (nenhum valor de documento)."""
    from . import __version__
    from .datasets import load_dataset, resolve_dataset
    from .datasets.corrections import apply_corrections, count_applicable, load_corrections
    from .runner import load_run, sha256_file

    manifest, records = load_run(run_dir)
    ds = manifest["dataset"]
    spec = resolve_dataset(ds["name"], ds["split"], data_dir)
    if ds.get("sha256") and sha256_file(spec.path) != ds["sha256"]:
        raise ValueError(f"{spec.path} não é o mesmo arquivo usado no run (sha256 diferente).")
    docs = load_dataset(ds["name"], ds["split"], data_dir=data_dir)
    n_corr = 0
    if corrections is not None:
        fixes = load_corrections(corrections)
        n_corr = count_applicable(docs, fixes)
        docs = apply_corrections(docs, fixes)
    # Avalia os documentos que o run cobriu (ex.: --limit); os sem registro contam sem resposta.
    if (ids := manifest.get("doc_ids")) is not None:
        wanted = set(ids)
        docs = [d for d in docs if d.id in wanted]
    rows = _evaluate_docs(docs, records)

    types = sorted({row["type"] for row in rows})
    by_type = {}
    for t in types:
        trows = [row for row in rows if row["type"] == t]
        by_type[t] = _summary(trows, n_boot=n_boot, seed=seed, stratify=False) | {
            "fields": _field_table(trows, n_boot=n_boot, seed=seed)
        }
    return {
        "meta": {
            "model": manifest.get("model"),
            "dataset": ds,
            "n_docs": len(docs),
            "n_records": sum(row["record"] is not None for row in rows),
            "prompt_sha256": manifest.get("prompt_sha256"),
            "corrections": (
                {
                    "file": corrections.name,
                    "sha256": sha256_file(corrections),
                    "applied": n_corr,
                }
                if corrections is not None
                else None
            ),
            "bootstrap": {"n_boot": n_boot, "seed": seed, "level": 0.95, "unit": "documento"},
            "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "package_version": __version__,
        },
        "overall": _summary(rows, n_boot=n_boot, seed=seed, stratify=True),
        "by_type": by_type,
        "cost": _cost([row["record"] for row in rows if row["record"]], manifest),
        "docs": [
            {
                "id": row["id"],
                "type": row["type"],
                "fields": {
                    n: [r.outcome.value, r.detail] if r.detail else r.outcome.value
                    for n, r in row["fields"].items()
                },
            }
            for row in rows
        ],
    }


# --- Markdown ------------------------------------------------------------------------------

TYPE_NAMES = {"cnh": "CNH", "rg": "RG", "invoice": "Fatura (PT)"}


def _pct(x: float | None) -> str:
    return "n/d" if x is None or x != x else f"{x:.0%}"


def _ci(ci: list[float]) -> str:
    lo, hi = ci
    return "n/d" if lo != lo else f"{lo:.0%}–{hi:.0%}"


def _num(x: float | None, fmt: str = ".1f") -> str:
    return "n/d" if x is None else format(x, fmt).replace(".", ",")


def to_markdown(report: dict[str, Any]) -> str:
    meta, overall, cost = report["meta"], report["overall"], report["cost"]
    model = meta.get("model") or {}
    ds = meta["dataset"]
    corr = meta.get("corrections")
    lines = [
        f"# {model.get('name', '?')} em {ds['name']} ({ds['split']})",
        "",
        f"- Modelo: `{model.get('model', '?')}` via {model.get('provider', '?')}",
        f"- Documentos: {meta['n_docs']} ({meta['n_records']} com registro do runner)",
        "- Gabarito: "
        + (f"com {corr['applied']} correções revisadas" if corr else "original, sem correções"),
        f"- IC 95% por bootstrap de documentos ({meta['bootstrap']['n_boot']} reamostragens)",
        "",
        "## Resumo",
        "",
        "| Tipo | Docs | Campos | Acerto | IC 95% | Docs 100% | Erros de leitura "
        "| Erros de estrutura | Só formato |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]

    def summary_row(name: str, s: dict[str, Any]) -> str:
        return (
            f"| {name} | {s['n_docs']} | {s['n_fields']} | {_pct(s['accuracy'])} "
            f"| {_ci(s['ci95'])} | {s['docs_all_correct']} | {s['errors']['leitura']} "
            f"| {s['errors']['estrutura']} | {s['correct_format_only']} |"
        )

    for t, s in report["by_type"].items():
        lines.append(summary_row(TYPE_NAMES.get(t, t), s))
    lines.append(summary_row("**Total**", overall))
    lines += [
        "",
        "Erro de leitura: o campo foi achado e lido errado (inclui DV inválido e dia e mês "
        "trocados). Erro de estrutura: omitido, inventado, valor do campo vizinho, tipo que não "
        "converte ou documento sem resposta. Só formato: acertos que diferem do gabarito só na "
        "formatação (máscara, data dd/mm/aaaa, caixa).",
        "",
        "## Custo e latência",
        "",
    ]
    lat = cost["latency_s"]
    lines += [
        f"- Chamadas: {cost['n_calls']}, falhas: {cost['n_errors']}; medido em "
        f"{', '.join(cost['measured_on']) or 'n/d'}",
        (
            f"- Latência por documento: p50 {_num(lat['p50'])} s, p95 {_num(lat['p95'])} s, "
            f"máx. {_num(lat['max'])} s"
            if lat
            else "- Latência: n/d"
        ),
        f"- Tokens médios por documento: {_num(cost['tokens_mean']['input'], '.0f')} de entrada, "
        f"{_num(cost['tokens_mean']['output'], '.0f')} de saída",
    ]
    c = cost["cost_usd"]
    if c:
        p = c["price_per_mtok"] or {}
        lines.append(
            f"- Custo: US$ {_num(c['per_1000_docs'], '.2f')} por mil documentos "
            f"(US$ {_num(c['total'], '.4f')} nesta rodada), com preço de US$ "
            f"{_num(p.get('input'), '.2f')} / {_num(p.get('output'), '.2f')} por milhão de tokens "
            f"de entrada / saída, conferido em {c['price_date'] or 'data não informada'}"
        )
    else:
        lines.append("- Custo: n/d (sem preço configurado no models.toml)")

    for t, s in report["by_type"].items():
        lines += [
            "",
            f"## {TYPE_NAMES.get(t, t)}",
            "",
            "| Campo | Tipo | n | Acerto | IC 95% | Errado | Omitido | Inventado | Diagnósticos |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
        for name, f in s["fields"].items():
            o = f["outcomes"]
            diag = ", ".join(f"{k.split(':', 1)[1]} {v}" for k, v in f["details"].items()) or "-"
            lines.append(
                f"| {name} | {f['kind']} | {f['n']} | {_pct(f['accuracy'])} | {_ci(f['ci95'])} "
                f"| {o.get('errado', 0)} | {o.get('omitido', 0)} | {o.get('inventado', 0)} "
                f"| {diag} |"
            )
    return "\n".join(lines) + "\n"


def write_report(report: dict[str, Any], out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    js, md = out_dir / REPORT_JSON, out_dir / REPORT_MD
    js.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md.write_text(to_markdown(report), encoding="utf-8")
    return js, md


def regress(baseline: Path, current: Path, max_drop: float) -> bool:
    """Modo de regressão para CI: False se algum campo cair mais que max_drop (fase 4)."""
    raise NotImplementedError
