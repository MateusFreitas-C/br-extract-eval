"""Semana 1: rodar o ExtractBench em 20 documentos brasileiros.

    python scripts/semana1.py predict --model qwen-hf      # gera saídas do modelo
    python scripts/semana1.py evaluate --model qwen-hf     # avalia com o ExtractBench
    python scripts/semana1.py probe                        # erros sintéticos, sem modelo

Só usa métricas determinísticas do ExtractBench (nenhuma chamada a LLM-juiz).
Para cada falha, verifica se era só diferença de formato (máscara, data, caixa):
é isso que mostra o que um comparador brasileiro mudaria.

Com --br, `evaluate` e `probe` usam o adaptador da fase 2 (br_extract_eval.extractbench):
métricas br_*, coerção por campo e desfecho por campo (omitido, inventado, errado).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from br_extract_eval.datasets.br_doc import load, parse_dataset_schema  # noqa: E402
from br_extract_eval.env import load_dotenv  # noqa: E402

PARQUET = ROOT / "data/raw/br-doc-extraction/data/test-00000-of-00001.parquet"
OUT = ROOT / "outputs/semana1"
PER_TYPE = {"cnh": 7, "rg": 7, "invoice": 6}
SEED = 20261126
ID_FIELDS = re.compile(r"cpf|doc_identidade|registro_geral|invoice_number|nif")


def sample():
    import pyarrow.parquet as pq

    rows = pq.read_table(PARQUET).to_pylist()
    docs = list(load(PARQUET))
    by_type = defaultdict(list)
    for doc, row in zip(docs, rows, strict=True):
        by_type[doc.doc_type].append((doc, parse_dataset_schema(row["schema"])))
    rng = random.Random(SEED)
    chosen = []
    for t, n in PER_TYPE.items():
        chosen += rng.sample(by_type[t], n)
    return chosen


def eb_schema(raw_fields: dict) -> dict:
    """Schema do ExtractBench com métrica determinística por campo."""
    props = {}
    for name, spec in raw_fields.items():
        t = spec.get("type", "string")
        if t == "number":
            props[name] = {
                "type": "number",
                "evaluation_config": {
                    "metrics": [{"metric_id": "number_tolerance", "params": {"tolerance": 0.01}}]
                },
            }
        elif t in ("date", "enum") or ID_FIELDS.search(name):
            props[name] = {"type": "string", "evaluation_config": "string_exact"}
        else:
            props[name] = {
                "type": "string",
                "evaluation_config": {
                    "metrics": [{"metric_id": "string_fuzzy", "params": {"threshold": 0.85}}]
                },
            }
    return {"type": "object", "properties": props}


# --- diagnóstico: a falha era só de formato? ---------------------------------


def _digits(v):
    return re.sub(r"\D", "", str(v))


def _date(v):
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(str(v).strip(), fmt).date()
        except ValueError:
            pass
    return None


def _text(v):
    s = unicodedata.normalize("NFKD", str(v)).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", re.sub(r"[^\w ]", " ", s)).strip().lower()


def format_only(field_type: str, name: str, gold, pred) -> str | None:
    """Nome da normalização que faria gold == pred, ou None se o erro é real."""
    if gold is None or pred is None:
        return None
    if field_type == "date" and _date(gold) and _date(gold) == _date(pred):
        return "data"
    if ID_FIELDS.search(name) and _digits(gold) and _digits(gold) == _digits(pred):
        return "mascara"
    if _text(gold) == _text(pred):
        return "caixa/acento/pontuacao"
    return None


# --- comandos -----------------------------------------------------------------


def cmd_predict(args):
    from br_extract_eval.models import load_model
    from br_extract_eval.models.prompt import build_prompt

    model = load_model(args.model, ROOT / "models.toml")
    out = OUT / args.model
    out.mkdir(parents=True, exist_ok=True)
    for doc, _ in sample():
        path = out / f"{doc.id}.json"
        if path.exists() and not args.force:
            continue
        rec = {"id": doc.id, "type": doc.doc_type, "expected": doc.expected}
        try:
            r = model.extract(doc.image, doc.schema, build_prompt(doc.schema))
            rec |= {
                "output": r.output,
                "latency_s": r.latency_s,
                "input_tokens": r.input_tokens,
                "output_tokens": r.output_tokens,
                "cost_usd": r.cost_usd,
            }
        except Exception as e:  # registra e segue: falha de parse também é resultado
            rec |= {"output": None, "error": f"{type(e).__name__}: {e}"[:500]}
        path.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
        print(doc.id, doc.doc_type, "erro" if rec.get("error") else f"{rec['latency_s']:.1f}s")


def evaluate(records, raw_schemas) -> dict:
    from extract_bench.evaluation.structured_evaluator import (
        StructuredEvaluator,
        StructuredEvaluatorConfig,
    )

    ev = StructuredEvaluator(StructuredEvaluatorConfig(metrics=[]))
    stats = defaultdict(Counter)  # (tipo, campo) -> passed/failed/format_only/...
    examples = []
    for rec in records:
        raw = raw_schemas[rec["id"]]
        pred = rec.get("output")
        if pred is None:
            stats[(rec["type"], "<documento>")]["erro_modelo"] += 1
            continue
        try:
            res = asyncio.run(ev.evaluate_async(eb_schema(raw), rec["expected"], pred))
        except ValueError as e:
            # O ExtractBench aborta o documento inteiro se um valor não bate com o tipo do schema.
            stats[(rec["type"], "<documento>")]["abortado_tipo"] += 1
            if len(examples) < 15:
                examples.append((rec["id"], "<documento>", str(e)[:90], None, "abortado"))
            continue
        for path, metrics in res["results"].items():
            field = path.rsplit(".", 1)[-1]
            if field not in raw:
                continue
            for mr in metrics.values():
                key = (rec["type"], field)
                stats[key]["total"] += 1
                if mr.passed:
                    stats[key]["passou"] += 1
                    continue
                g, p = rec["expected"].get(field), pred.get(field)
                kind = format_only(raw[field].get("type", "string"), field, g, p)
                if kind:
                    stats[key][f"so_formato:{kind}"] += 1
                elif g is None:
                    stats[key]["inventado"] += 1
                elif p is None:
                    stats[key]["omitido"] += 1
                else:
                    stats[key]["errado"] += 1
                if len(examples) < 15:
                    examples.append((rec["id"], field, g, p, kind or "real"))
    return {"stats": stats, "examples": examples}


def br_kind(name: str, spec: dict) -> str:
    """Tipo brasileiro de cada campo do schema do dataset."""
    t = spec.get("type", "string")
    if t == "number":
        return "moeda"
    if t in ("date", "enum"):
        return {"date": "data", "enum": "enum"}[t]
    if "cpf" in name:
        return "cpf"
    if ID_FIELDS.search(name):
        return "identificador"
    return "texto"


def br_schema(raw_fields: dict) -> dict:
    from br_extract_eval.extractbench import field_schema

    props = {}
    for name, spec in raw_fields.items():
        kind = br_kind(name, spec)
        # texto com o mesmo limiar do string_fuzzy da rodada da semana 1
        props[name] = field_schema(kind, threshold=0.85) if kind == "texto" else field_schema(kind)
    return {"type": "object", "properties": props}


def evaluate_br(records, raw_schemas) -> dict:
    from br_extract_eval.extractbench import evaluate as br_evaluate

    stats = defaultdict(Counter)
    examples = []
    for rec in records:
        raw = raw_schemas[rec["id"]]
        res = br_evaluate(br_schema(raw), rec["expected"], rec.get("output"))
        if rec.get("output") is None:
            stats[(rec["type"], "<documento>")]["erro_modelo"] += 1
        for field, r in res.fields.items():
            c = stats[(rec["type"], field)]
            c["total"] += 1
            c[r.outcome.value] += 1
            if r.detail:
                c[f"{r.outcome.value}:{r.detail}"] += 1
            if not r.ok and len(examples) < 15:
                g, p = rec["expected"].get(field), (rec.get("output") or {}).get(field)
                examples.append((rec["id"], field, g, p, r.outcome.value, r.detail))
    return {"stats": stats, "examples": examples}


def print_summary_br(result, title):
    stats = result["stats"]
    print(f"\n## {title}\n")
    print("| Tipo | Campo | Total | Correto | Só formato | Errado | Omitido | Inventado |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- |")
    tot = Counter()
    for (t, f), c in sorted(stats.items()):
        if f == "<documento>":
            continue
        tot.update({k: v for k, v in c.items()})
        print(
            f"| {t} | {f} | {c['total']} | {c['correto']} | {c['correto:so_formato']} | "
            f"{c['errado']} | {c['omitido']} | {c['inventado']} |"
        )
    if tot["total"]:
        ok, n = tot["correto"], tot["total"]
        print(
            f"\nTotal: {ok}/{n} corretos ({ok / n:.0%}); "
            f"{tot['correto:so_formato']} só passaram pela normalização; "
            f"{tot['errado']} errados, {tot['omitido']} omitidos, {tot['inventado']} inventados."
        )
    erros_modelo = sum(c["erro_modelo"] for c in stats.values())
    print(f"Documentos sem saída do modelo: {erros_modelo}. Documentos abortados: 0.")
    diag = Counter()
    for c in stats.values():
        diag.update({k: v for k, v in c.items() if ":" in k})
    print("Diagnósticos:", dict(diag))
    print("\nExemplos:")
    for ex in result["examples"]:
        print("  ", ex)


def print_summary(result, title):
    stats = result["stats"]
    print(f"\n## {title}\n")
    print("| Tipo | Campo | Total | Passou | Só formato | Erro real | Doc abortado |")
    print("| --- | --- | --- | --- | --- | --- | --- |")
    tot = Counter()
    for (t, f), c in sorted(stats.items()):
        fmt = sum(v for k, v in c.items() if k.startswith("so_formato"))
        real = c["errado"] + c["omitido"] + c["inventado"]
        tot.update(total=c["total"], passou=c["passou"], fmt=fmt, real=real)
        ab = c["abortado_tipo"] + c["erro_modelo"]
        tot.update(abortados=ab)
        print(f"| {t} | {f} | {c['total']} | {c['passou']} | {fmt} | {real} | {ab} |")
    if tot["total"]:
        print(
            f"\nTotal: {tot['passou']}/{tot['total']} passaram "
            f"({tot['passou'] / tot['total']:.0%}); "
            f"{tot['fmt']} falhas eram só formato; {tot['real']} erros reais; "
            f"{tot['abortados']} documentos não puderam ser avaliados."
        )
        print(f"Com normalização brasileira: {(tot['passou'] + tot['fmt']) / tot['total']:.0%}.")
    kinds = Counter()
    for c in stats.values():
        kinds.update({k: v for k, v in c.items() if k not in ("total", "passou")})
    print("Falhas por tipo:", dict(kinds))
    print("\nExemplos:")
    for ex in result["examples"]:
        print("  ", ex)


def _raw_schemas():
    return {doc.id: raw for doc, raw in sample()}


def cmd_evaluate(args):
    records = [json.loads(p.read_text()) for p in sorted((OUT / args.model).glob("*.json"))]
    if not records:
        sys.exit(f"Nenhuma saída em {OUT / args.model}; rode `predict` antes.")
    errs = [r for r in records if r.get("error")]
    title = f"ExtractBench — {args.model} ({len(records)} docs, {len(errs)} erros)"
    if args.br:
        print_summary_br(evaluate_br(records, _raw_schemas()), title + " — métricas br_*")
    else:
        print_summary(evaluate(records, _raw_schemas()), title)
    ok = [r for r in records if not r.get("error")]
    if ok:
        lat = sorted(r["latency_s"] for r in ok)
        print(f"\nLatência p50 {lat[len(lat) // 2]:.1f}s, máx {lat[-1]:.1f}s")
    for r in errs[:3]:
        print("Erro:", r["id"], r["error"][:200])


PERTURB = {
    "cpf": lambda v: _digits(v),  # sem máscara
    "date": lambda v: _date(v).strftime("%d/%m/%Y") if _date(v) else v,  # dd/mm/aaaa
    "name": lambda v: v.title(),  # caixa
}


def cmd_probe(args):
    """Gabarito com erros só de formato, que um humano consideraria corretos."""
    rng = random.Random(SEED)
    records, raws = [], {}
    for doc, raw in sample():
        pred = dict(doc.expected)
        for f, spec in raw.items():
            v = pred.get(f)
            if not isinstance(v, str) or rng.random() > 0.5:
                continue
            if spec.get("type") == "date":
                pred[f] = PERTURB["date"](v)
            elif ID_FIELDS.search(f):
                pred[f] = PERTURB["cpf"](v)
            else:
                pred[f] = PERTURB["name"](v)
        records.append(
            {"id": doc.id, "type": doc.doc_type, "expected": doc.expected, "output": pred}
        )
        raws[doc.id] = raw
    title = "Sonda: saídas corretas com formato diferente"
    if args.br:
        print_summary_br(evaluate_br(records, raws), title + " — métricas br_*")
    else:
        print_summary(evaluate(records, raws), title)


def main():
    load_dotenv(ROOT / ".env")
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    pr = sub.add_parser("predict")
    pr.add_argument("--model", required=True)
    pr.add_argument("--force", action="store_true")
    ev = sub.add_parser("evaluate")
    ev.add_argument("--model", required=True)
    ev.add_argument("--br", action="store_true", help="avalia com as métricas br_* (fase 2)")
    sub.add_parser("probe").add_argument("--br", action="store_true")
    args = p.parse_args()
    {"predict": cmd_predict, "evaluate": cmd_evaluate, "probe": cmd_probe}[args.cmd](args)


if __name__ == "__main__":
    main()
