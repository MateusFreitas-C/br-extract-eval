"""Comparação entre rodadas: modo de regressão para CI e ranking de modelos.

As duas operações partem de `report.json` (gravado por `br-extract-eval report`) e comparam o
desfecho de cada campo **documento a documento**. Por isso só aceitam rodadas comparáveis: mesmo
arquivo de dataset, mesmas correções do gabarito e mesmos documentos. O prompt pode mudar (é o que
se quer testar ao mexer nele), mas o relatório avisa.

Regra do modo de regressão: um escopo (o total, um tipo de documento ou um campo) regride quando
o acerto cai mais que `max_drop` **e** o IC 95% pareado da diferença fica todo abaixo de zero.
A primeira condição ignora quedas pequenas demais para importar; a segunda ignora quedas que a
variação de uma rodada para outra explica. Com `ignore_ci`, vale só o limite.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .report import REPORT_JSON, TYPE_NAMES, _ci, _num, _pct
from .stats import paired_bootstrap_diff

REGRESS_JSON = "regress.json"
REGRESS_MD = "regress.md"
RANKING_JSON = "ranking.json"
RANKING_MD = "ranking.md"
_EPS = 1e-12


class NotComparableError(ValueError):
    """As duas rodadas não avaliam a mesma coisa (dataset, gabarito ou documentos)."""


def load_report(path: str | Path) -> dict[str, Any]:
    """Lê um `report.json`, ou o `report.json` de dentro de uma pasta."""
    p = Path(path)
    if p.is_dir():
        p = p / REPORT_JSON
    report = json.loads(p.read_text(encoding="utf-8"))
    if "docs" not in report:
        raise ValueError(f"{p}: relatório sem desfechos por documento (gerado antes da fase 3?)")
    return report


def label(report: dict[str, Any]) -> str:
    return (report["meta"].get("model") or {}).get("name") or "?"


def _corrections_sha(report: dict[str, Any]) -> str | None:
    corr = report["meta"].get("corrections")
    return corr.get("sha256") if corr else None


def check_comparable(a: dict[str, Any], b: dict[str, Any]) -> list[str]:
    """Levanta NotComparableError se as rodadas não puderem ser comparadas; devolve avisos."""
    ma, mb = a["meta"], b["meta"]
    da, db = ma["dataset"], mb["dataset"]
    if (da["name"], da["split"]) != (db["name"], db["split"]):
        raise NotComparableError(
            f"datasets diferentes: {da['name']}/{da['split']} e {db['name']}/{db['split']}"
        )
    if da.get("sha256") != db.get("sha256"):
        raise NotComparableError("o arquivo do dataset mudou entre as rodadas (sha256 diferente)")
    if _corrections_sha(a) != _corrections_sha(b):
        raise NotComparableError(
            "correções do gabarito diferentes (gere os dois relatórios com o mesmo arquivo, "
            "ou os dois com --no-corrections)"
        )
    ids_a = {d["id"] for d in a["docs"]}
    ids_b = {d["id"] for d in b["docs"]}
    if ids_a != ids_b:
        raise NotComparableError(
            f"documentos diferentes: {len(ids_a - ids_b)} só em {label(a)}, "
            f"{len(ids_b - ids_a)} só em {label(b)}"
        )
    warnings = []
    if ma.get("prompt_sha256") != mb.get("prompt_sha256"):
        warnings.append("prompt diferente entre as rodadas")
    if ma.get("package_version") != mb.get("package_version"):
        warnings.append(
            f"versões diferentes do br-extract-eval ({ma.get('package_version')} e "
            f"{mb.get('package_version')})"
        )
    return warnings


# --- diferença pareada ----------------------------------------------------------------------


def _ok(outcome: Any) -> bool:
    return (outcome[0] if isinstance(outcome, list) else outcome) == "correto"


def _by_doc(report: dict[str, Any]) -> dict[str, tuple[str, dict[str, bool]]]:
    return {
        d["id"]: (d["type"], {f: _ok(o) for f, o in d["fields"].items()}) for d in report["docs"]
    }


def _row(
    triples: list[tuple[int, int, int]],
    strata: list[str] | None,
    *,
    n_boot: int,
    seed: int,
) -> dict[str, Any]:
    ca = sum(x for x, _, _ in triples)
    cb = sum(y for _, y, _ in triples)
    t = sum(z for _, _, z in triples)
    lo, hi = paired_bootstrap_diff(triples, strata=strata, n_boot=n_boot, seed=seed)
    return {
        "n_docs": sum(z > 0 for _, _, z in triples),
        "n_fields": t,
        "a": ca / t if t else None,
        "b": cb / t if t else None,
        "delta": (cb - ca) / t if t else None,
        "ci95": [lo, hi],
    }


def diff(
    a: dict[str, Any], b: dict[str, Any], *, n_boot: int = 1000, seed: int = 20261202
) -> dict[str, Any]:
    """Diferença B − A no total, por tipo e por campo, com IC pareado por documento.

    Só entram os campos avaliados nas duas rodadas; os que existem de um lado só são listados à
    parte (acontece se a tabela de campos canônicos mudou entre as versões).
    """
    warnings = check_comparable(a, b)
    da, db = _by_doc(a), _by_doc(b)
    doc_rows: list[tuple[str, str, dict[str, tuple[bool, bool]]]] = []
    only_a: set[tuple[str, str]] = set()
    only_b: set[tuple[str, str]] = set()
    for doc_id, (doc_type, fa) in da.items():
        fb = db[doc_id][1]
        common = {f: (fa[f], fb[f]) for f in fa if f in fb}
        only_a |= {(doc_type, f) for f in fa if f not in fb}
        only_b |= {(doc_type, f) for f in fb if f not in fa}
        doc_rows.append((doc_id, doc_type, common))

    def triples(rows):
        return [
            (sum(x for x, _ in fs.values()), sum(y for _, y in fs.values()), len(fs))
            for _, _, fs in rows
        ]

    overall = _row(triples(doc_rows), [t for _, t, _ in doc_rows], n_boot=n_boot, seed=seed)
    types = sorted({t for _, t, _ in doc_rows}, key=lambda t: list(a["by_type"]).index(t))
    by_type = {
        t: _row(triples([r for r in doc_rows if r[1] == t]), None, n_boot=n_boot, seed=seed)
        for t in types
    }
    fields = []
    for t in types:
        names: dict[str, None] = {}
        for _, dt, fs in doc_rows:
            if dt == t:
                names.update(dict.fromkeys(fs))
        for f in names:
            tr = [
                (int(fs[f][0]), int(fs[f][1]), 1) for _, dt, fs in doc_rows if dt == t and f in fs
            ]
            fields.append({"type": t, "field": f} | _row(tr, None, n_boot=n_boot, seed=seed))
    return {
        "a": label(a),
        "b": label(b),
        "n_docs": len(doc_rows),
        "warnings": warnings,
        "overall": overall,
        "by_type": by_type,
        "fields": fields,
        "only_a": sorted(only_a),
        "only_b": sorted(only_b),
        "bootstrap": {"n_boot": n_boot, "seed": seed, "level": 0.95, "unit": "documento"},
    }


# --- modo de regressão ----------------------------------------------------------------------


def _status(row: dict[str, Any], max_drop: float, ignore_ci: bool) -> str:
    d, (lo, hi) = row["delta"], row["ci95"]
    if d is None:
        return "sem dados"
    if d < -max_drop - _EPS:
        return "regrediu" if ignore_ci or hi < 0 else "queda dentro do ruído"
    if d > max_drop + _EPS:
        return "melhorou" if ignore_ci or lo > 0 else "alta dentro do ruído"
    return "estável"


def regress(
    baseline: dict[str, Any],
    current: dict[str, Any],
    *,
    max_drop: float = 0.02,
    ignore_ci: bool = False,
    n_boot: int = 1000,
    seed: int = 20261202,
) -> dict[str, Any]:
    """Compara a rodada atual com o baseline; `result["passed"]` diz se o CI deve passar."""
    d = diff(baseline, current, n_boot=n_boot, seed=seed)
    rows = [{"scope": "total"} | d["overall"]]
    rows += [{"scope": "tipo", "type": t} | r for t, r in d["by_type"].items()]
    rows += [{"scope": "campo"} | r for r in d["fields"]]
    for r in rows:
        r["status"] = _status(r, max_drop, ignore_ci)
    regressions = [r for r in rows if r["status"] == "regrediu"]
    return {
        "baseline": d["a"],
        "current": d["b"],
        "n_docs": d["n_docs"],
        "rule": {"max_drop": max_drop, "ignore_ci": ignore_ci},
        "passed": not regressions,
        "n_regressions": len(regressions),
        "warnings": d["warnings"],
        "rows": rows,
        "only_baseline": d["only_a"],
        "only_current": d["only_b"],
        "bootstrap": d["bootstrap"],
    }


def _pp(x: float | None) -> str:
    if x is None or x != x:
        return "n/d"
    return ("+" if x > 0 else "") + _num(100 * x, ".1f") + " p.p."


def _ci_pp(ci: Sequence[float]) -> str:
    lo, hi = ci
    if lo != lo:
        return "n/d"
    return f"{_pp(lo)} a {_pp(hi)}"


def _scope_name(r: dict[str, Any]) -> str:
    if r["scope"] == "total":
        return "**Total**"
    t = TYPE_NAMES.get(r["type"], r["type"])
    return t if r["scope"] == "tipo" else f"{t} · {r['field']}"


_STATUS_ORDER = {
    "regrediu": 0,
    "queda dentro do ruído": 1,
    "melhorou": 2,
    "alta dentro do ruído": 3,
    "estável": 4,
    "sem dados": 5,
}


def regress_markdown(result: dict[str, Any]) -> str:
    rule = result["rule"]
    lines = [
        f"# Regressão: {result['baseline']} → {result['current']}",
        "",
        f"- Documentos: {result['n_docs']}, comparados um a um",
        f"- Regra: regride se o acerto cair mais de {_num(100 * rule['max_drop'], '.1f')} p.p."
        + ("" if rule["ignore_ci"] else " e o IC 95% pareado da diferença ficar abaixo de zero"),
        "- **Resultado: "
        + (
            "passou, nenhuma regressão**"
            if result["passed"]
            else f"falhou, {result['n_regressions']} regressão(ões)**"
        ),
    ]
    lines += [f"- Aviso: {w}" for w in result["warnings"]]
    if result["only_baseline"] or result["only_current"]:
        lines.append(
            f"- Campos fora da comparação: {len(result['only_baseline'])} só no baseline, "
            f"{len(result['only_current'])} só na rodada atual"
        )
    head = [r for r in result["rows"] if r["scope"] != "campo"]
    fields = [r for r in result["rows"] if r["scope"] == "campo" and r["delta"]]
    fields.sort(key=lambda r: (_STATUS_ORDER[r["status"]], r["delta"]))
    lines += [
        "",
        "| Escopo | n | Baseline | Atual | Diferença | IC 95% da diferença | Situação |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in head + fields:
        n = r["n_fields"] if r["scope"] == "campo" else r["n_docs"]
        lines.append(
            f"| {_scope_name(r)} | {n} | {_pct(r['a'])} | {_pct(r['b'])} | {_pp(r['delta'])} "
            f"| {_ci_pp(r['ci95'])} | {r['status']} |"
        )
    n_same = sum(1 for r in result["rows"] if r["scope"] == "campo" and not r["delta"])
    lines += [
        "",
        f"Campos sem mudança no acerto ({n_same}) não aparecem. n é o número de documentos no "
        "total e nos tipos, e o de documentos com o campo nas linhas de campo.",
    ]
    return "\n".join(lines) + "\n"


# --- ranking --------------------------------------------------------------------------------


def rank(
    reports: Sequence[dict[str, Any]], *, n_boot: int = 1000, seed: int = 20261202
) -> dict[str, Any]:
    """Ranking de rodadas comparáveis, por acerto geral, por tipo e por campo."""
    if len(reports) < 2:
        raise ValueError("o ranking precisa de pelo menos 2 relatórios")
    names = [label(r) for r in reports]
    if len(set(names)) != len(names):
        raise ValueError(f"nomes de modelo repetidos: {names}")
    warnings: list[str] = []
    first = reports[0]
    for r in reports[1:]:
        warnings += [f"{label(first)} × {label(r)}: {w}" for w in check_comparable(first, r)]
    ordered = sorted(reports, key=lambda r: -(r["overall"]["accuracy"] or 0))
    leader = ordered[0]

    models = []
    for r in ordered:
        o, c = r["overall"], r["cost"]
        lat = c.get("latency_s") or {}
        cost = c.get("cost_usd") or {}
        row = {
            "name": label(r),
            "model": (r["meta"].get("model") or {}).get("model"),
            "accuracy": o["accuracy"],
            "ci95": o["ci95"],
            "errors": o["errors"],
            "docs_all_correct": o["docs_all_correct"],
            "n_docs": o["n_docs"],
            "latency_p50": lat.get("p50"),
            "latency_p95": lat.get("p95"),
            "cost_per_1000": cost.get("per_1000_docs"),
            "price_date": cost.get("price_date"),
            "measured_on": c.get("measured_on"),
            "n_errors": c.get("n_errors"),
        }
        if r is not leader:
            d = diff(leader, r, n_boot=n_boot, seed=seed)["overall"]
            row["vs_leader"] = {"delta": d["delta"], "ci95": d["ci95"]}
        models.append(row)

    types = list(leader["by_type"])
    by_type = {
        t: {
            label(r): {
                "accuracy": r["by_type"][t]["accuracy"],
                "ci95": r["by_type"][t]["ci95"],
            }
            for r in ordered
            if t in r["by_type"]
        }
        for t in types
    }

    docs = {label(r): _by_doc(r) for r in ordered}
    fields: dict[str, list[dict[str, Any]]] = {}
    for t in types:
        names_t: dict[str, None] = {}
        for r in ordered:
            names_t.update(dict.fromkeys(r["by_type"].get(t, {}).get("fields", {})))
        rows = []
        for f in names_t:
            acc = {
                label(r): r["by_type"][t]["fields"][f]["accuracy"]
                for r in ordered
                if f in r["by_type"].get(t, {}).get("fields", {})
            }
            n = max(r["by_type"][t]["fields"][f]["n"] for r in ordered if label(r) in acc)
            best = max(acc, key=lambda m: acc[m])
            worst = min(acc, key=lambda m: acc[m])
            significant = False
            if best != worst and acc[best] != acc[worst]:
                tr = [
                    (int(docs[worst][i][1][f]), int(docs[best][i][1][f]), 1)
                    for i, (dt, fs) in docs[worst].items()
                    if dt == t and f in fs and f in docs[best][i][1]
                ]
                lo, _ = paired_bootstrap_diff(tr, n_boot=n_boot, seed=seed)
                significant = lo > 0
            rows.append(
                {
                    "field": f,
                    "n": n,
                    "accuracy": acc,
                    "best": best,
                    "worst": worst,
                    "significant": significant,
                }  # fmt: skip
            )
        fields[t] = rows

    meta = leader["meta"]
    return {
        "dataset": meta["dataset"],
        "corrections": meta.get("corrections"),
        "n_docs": leader["overall"]["n_docs"],
        "warnings": warnings,
        "models": models,
        "by_type": by_type,
        "fields": fields,
        "bootstrap": {"n_boot": n_boot, "seed": seed, "level": 0.95, "unit": "documento"},
    }


def rank_markdown(ranking: dict[str, Any]) -> str:
    ds, corr = ranking["dataset"], ranking["corrections"]
    names = [m["name"] for m in ranking["models"]]
    leader = names[0]
    lines = [
        f"# Ranking em {ds['name']} ({ds['split']})",
        "",
        f"- Documentos: {ranking['n_docs']}, os mesmos para todos os modelos",
        "- Gabarito: "
        + (f"com {corr['applied']} correções revisadas" if corr else "original, sem correções"),
        f"- IC 95% por bootstrap de documentos ({ranking['bootstrap']['n_boot']} reamostragens); "
        "diferenças com IC pareado (o mesmo documento dos dois lados)",
    ]
    lines += [f"- Aviso: {w}" for w in ranking["warnings"]]
    lines += [
        "",
        "## Geral",
        "",
        "| # | Modelo | Acerto | IC 95% | Diferença para o 1º (IC 95%) | Erros de leitura "
        "| Erros de estrutura | Docs 100% | Latência p50 / p95 | US$ por mil docs | Medido em |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for i, m in enumerate(ranking["models"], 1):
        vs = m.get("vs_leader")
        vs_txt = f"{_pp(vs['delta'])} ({_ci_pp(vs['ci95'])})" if vs else "—"
        cost = "n/d" if m["cost_per_1000"] is None else _num(m["cost_per_1000"], ".2f")
        lines.append(
            f"| {i} | {m['name']} (`{m['model']}`) | {_pct(m['accuracy'])} | {_ci(m['ci95'])} "
            f"| {vs_txt} | {m['errors']['leitura']} | {m['errors']['estrutura']} "
            f"| {m['docs_all_correct']} de {m['n_docs']} "
            f"| {_num(m['latency_p50'])} / {_num(m['latency_p95'])} s | {cost} "
            f"| {', '.join(m['measured_on'] or []) or 'n/d'} |"
        )
    lines += [
        "",
        f"Uma diferença para o 1º ({leader}) com IC todo abaixo de zero é uma desvantagem real; "
        "se o IC cruza o zero, os dois empatam dentro do que esta amostra consegue separar.",
        "",
        "## Por tipo de documento",
        "",
        "| Tipo | " + " | ".join(names) + " |",
        "| --- | " + " | ".join("---" for _ in names) + " |",
    ]
    for t, accs in ranking["by_type"].items():
        best = max(accs.values(), key=lambda v: v["accuracy"] or 0)["accuracy"]
        cells = []
        for n in names:
            v = accs.get(n)
            if v is None:
                cells.append("—")
                continue
            txt = f"{_pct(v['accuracy'])} ({_ci(v['ci95'])})"
            cells.append(f"**{txt}**" if v["accuracy"] == best else txt)
        lines.append(f"| {TYPE_NAMES.get(t, t)} | " + " | ".join(cells) + " |")

    for t, rows in ranking["fields"].items():
        lines += [
            "",
            f"## {TYPE_NAMES.get(t, t)}: por campo",
            "",
            "| Campo | n | " + " | ".join(names) + " | Melhor × pior |",
            "| --- | --- | " + " | ".join("---" for _ in names) + " | --- |",
        ]
        for r in rows:
            top = max(r["accuracy"].values())
            cells = []
            for n in names:
                a = r["accuracy"].get(n)
                if a is None:
                    cells.append("—")
                else:
                    cells.append(f"**{_pct(a)}**" if a == top else _pct(a))
            gap = "diferença real" if r["significant"] else "dentro do ruído"
            if r["best"] == r["worst"] or max(r["accuracy"].values()) == min(
                r["accuracy"].values()
            ):
                gap = "empate"
            lines.append(f"| {r['field']} | {r['n']} | " + " | ".join(cells) + f" | {gap} |")
    lines += [
        "",
        "Melhor × pior: o IC 95% pareado da diferença entre o melhor e o pior modelo no campo. "
        '"Diferença real" quando o IC fica todo acima de zero.',
    ]
    return "\n".join(lines) + "\n"


def write_json_md(data: dict[str, Any], md: str, out_dir: Path, json_name: str, md_name: str):
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / json_name).write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / md_name).write_text(md, encoding="utf-8")
