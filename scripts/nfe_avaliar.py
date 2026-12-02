"""Avalia um modelo nas NF-e privadas contra o gabarito revisado.

    python scripts/nfe_avaliar.py predict --model qwen-hf
    python scripts/nfe_avaliar.py evaluate --model qwen-hf

Compara cada campo de duas formas:
- ingênua: string exata, como faria um avaliador genérico sem normalização;
- brasileira: comparadores que entendem chave, CNPJ, datas, números e texto.
Itens: alinhamento determinístico (br_extract_eval.align: guloso por valor total +
descrição), com precisão, revocação e F1 por item e por campo do item.

Só números agregados saem no terminal. Saídas por página ficam em
outputs/nfe/<modelo>/ (fora do git).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from nfe_preanotar import PROMPT, SCHEMA, to_jpeg  # noqa: E402

from br_extract_eval.align import ItemScores, align, item_scores  # noqa: E402
from br_extract_eval.comparators import FieldResult, compare  # noqa: E402
from br_extract_eval.env import load_dotenv  # noqa: E402

BASE = ROOT / "data/private/nfe"
OUT = ROOT / "outputs/nfe"
HEADER = [
    "tipo_documento", "chave_acesso", "numero", "serie", "data_emissao", "emitente_cnpj",
    "emitente_razao_social", "destinatario_documento", "valor_produtos", "desconto", "valor_total",
]  # fmt: skip


def gold_pages() -> list[dict]:
    golds = [json.loads(f.read_text()) for f in sorted((BASE / "gold").glob("*.json"))]
    return [g for g in golds if g["status"] != "excluido"]


def image_for(stem: str) -> Path:
    cands = sorted((BASE / "pages300").glob(f"{glob_escape(stem)}.*"))
    if not cands:
        raise FileNotFoundError(stem)
    return cands[0]


def glob_escape(s: str) -> str:
    return s.replace("[", "[[]").replace("*", "[*]").replace("?", "[?]")


# --- comparadores ------------------------------------------------------------

KIND = {
    "tipo_documento": "enum", "chave_acesso": "chave_nfe", "numero": "inteiro",
    "serie": "inteiro", "data_emissao": "data", "emitente_cnpj": "cnpj",
    "emitente_razao_social": "texto", "destinatario_documento": "cpf_cnpj",
    "valor_produtos": "moeda", "desconto": "moeda", "valor_total": "moeda",
}  # fmt: skip
ITEM_KIND = {
    "descricao": "texto", "quantidade": "quantidade",
    "valor_unitario": "moeda", "valor_total": "moeda",
}  # fmt: skip
ITEM_REQUIRED = ("quantidade", "valor_unitario", "valor_total")


def br_result(field: str, gold, pred) -> FieldResult:
    if field == "desconto":  # desconto zero e desconto ausente são a mesma coisa
        gold, pred = (None if v in (0, "0", "0,00") else v for v in (gold, pred))
    return compare(KIND[field], gold, pred)


def naive_equal(gold, pred) -> bool:
    return str(gold) == str(pred) if gold is not None else pred is None


# --- comandos ----------------------------------------------------------------


def cmd_predict(args):
    from br_extract_eval.models import load_model

    model = load_model(args.model, ROOT / "models.toml")
    prompt = PROMPT.format(schema=json.dumps(SCHEMA, ensure_ascii=False, indent=2))
    out = OUT / args.model
    out.mkdir(parents=True, exist_ok=True)

    def one(g):
        dst = out / f"{g['pagina']}.json"
        if dst.exists() and not args.force:
            return
        rec = {"pagina": g["pagina"]}
        try:
            r = model.extract(to_jpeg(image_for(g["pagina"])), SCHEMA, prompt)
            rec |= {"saida": r.output, "latency_s": r.latency_s,
                    "input_tokens": r.input_tokens, "output_tokens": r.output_tokens}  # fmt: skip
        except Exception as e:
            rec |= {"saida": None, "erro": f"{type(e).__name__}: {e}"[:300]}
        dst.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
        print("erro" if rec.get("erro") else "ok", g["pagina"][:50], flush=True)

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        list(ex.map(one, gold_pages()))


def cmd_evaluate(args):
    golds = {g["pagina"]: g for g in gold_pages()}
    preds = {}
    for f in (OUT / args.model).glob("*.json"):
        r = json.loads(f.read_text())
        preds[r["pagina"]] = r
    fields = defaultdict(lambda: [0, 0, 0])  # campo -> [br_ok, naive_ok, total]
    naive_items = defaultdict(int)  # campo do item -> naive_ok nos pares
    outcomes = Counter()  # (desfecho, diagnóstico) dos campos do cabeçalho errados
    items = ItemScores()
    errs = 0
    lats = []
    for stem, g in golds.items():
        gb = g["gabarito"]
        r = preds.get(stem)
        p = (r or {}).get("saida")
        if p is None:
            errs += 1
            p = {}
        else:
            lats.append(r["latency_s"])
        is_cont = gb.get("tipo_documento") == "continuacao"
        for f in HEADER:
            if is_cont and f != "tipo_documento":
                continue
            res = br_result(f, gb.get(f), p.get(f))
            fields[f][0] += res.ok
            fields[f][1] += naive_equal(gb.get(f), p.get(f))
            fields[f][2] += 1
            if not res.ok:
                outcomes[(f, res.outcome.value, res.detail or "")] += 1
        if g.get("avaliar_itens") is False:
            continue
        gi, pi = gb.get("itens") or [], p.get("itens") or []
        al = align(gi, pi, keys={"valor_total": "moeda"}, text_key="descricao")
        items += item_scores(gi, pi, al, fields=ITEM_KIND, required=ITEM_REQUIRED)
        for i, j, _ in al.pairs:
            for f in ITEM_KIND:
                naive_items[f] += naive_equal(gi[i].get(f), pi[j].get(f))

    n = len(golds)
    print(f"\n## {args.model}: {n} páginas, {errs} sem resposta válida")
    if lats:
        lats.sort()
        print(f"Latência p50 {lats[len(lats) // 2]:.1f}s, máx {lats[-1]:.1f}s")
    print("\n| Campo | Acerto (comparador BR) | Acerto (string exata) | n |")
    print("| --- | --- | --- | --- |")
    tot_b = tot_n = tot = 0
    for f in HEADER:
        b, nv, t = fields[f]
        tot_b, tot_n, tot = tot_b + b, tot_n + nv, tot + t
        print(f"| {f} | {b / t:.0%} | {nv / t:.0%} | {t} |")
    print(f"| **cabeçalho (todos)** | **{tot_b / tot:.0%}** | **{tot_n / tot:.0%}** | {tot} |")
    print("\nErros do cabeçalho por desfecho:")
    print("| Campo | Desfecho | Diagnóstico | n |")
    print("| --- | --- | --- | --- |")
    for (f, o, d), c in sorted(outcomes.items()):
        print(f"| {f} | {o} | {d or '-'} | {c} |")
    print("\nItens (pareados):")
    print("| Campo do item | Acerto BR | Acerto exato | pares |")
    print("| --- | --- | --- | --- |")
    for f, (b, t) in items.per_field.items():
        print(f"| {f} | {b / t:.0%} | {naive_items[f] / t:.0%} | {t} |")
    print(
        f"\nItens corretos (qtd, unitário e total certos): {items.correct} de "
        f"{items.n_expected} no gabarito, {items.n_predicted} previstos → "
        f"precisão {items.precision:.0%}, revocação {items.recall:.0%}, F1 {items.f1:.0%}"
    )


def main():
    load_dotenv(ROOT / ".env")
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    pr = sub.add_parser("predict")
    pr.add_argument("--model", required=True)
    pr.add_argument("--force", action="store_true")
    pr.add_argument("--workers", type=int, default=4)
    sub.add_parser("evaluate").add_argument("--model", required=True)
    a = p.parse_args()
    {"predict": cmd_predict, "evaluate": cmd_evaluate}[a.cmd](a)


if __name__ == "__main__":
    main()
