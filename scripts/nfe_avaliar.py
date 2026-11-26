"""Avalia um modelo nas NF-e privadas contra o gabarito revisado.

    python scripts/nfe_avaliar.py predict --model qwen-hf
    python scripts/nfe_avaliar.py evaluate --model qwen-hf

Compara cada campo de duas formas:
- ingênua: string exata, como faria um avaliador genérico sem normalização;
- brasileira: comparadores que entendem chave, CNPJ, datas, números e texto.
Itens: alinhamento determinístico (guloso por descrição + valor), com precisão,
revocação e F1 por item e por campo do item.

Só números agregados saem no terminal. Saídas por página ficam em
outputs/nfe/<modelo>/ (fora do git).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from nfe_preanotar import PROMPT, SCHEMA, to_jpeg  # noqa: E402

from br_extract_eval.comparators import chave_nfe  # noqa: E402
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


def _num(v):
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace("R$", "").replace(" ", "")
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _date(v):
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(str(v).strip()[:10], fmt).date()
        except ValueError:
            pass
    return None


def _text(v):
    s = unicodedata.normalize("NFKD", str(v)).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", re.sub(r"[^\w ]", " ", s)).strip().lower()


def _int(v):
    d = re.sub(r"\D", "", str(v))
    return int(d) if d else None


def br_equal(field: str, gold, pred) -> bool:
    if gold is None:
        return pred in (None, "", 0) if field == "desconto" else pred in (None, "")
    if pred is None:
        return False
    if field == "chave_acesso":
        return chave_nfe.equals(gold, pred)
    if field in ("emitente_cnpj", "destinatario_documento"):
        return re.sub(r"\D", "", str(gold)) == re.sub(r"\D", "", str(pred))
    if field in ("numero", "serie"):
        return _int(gold) == _int(pred)
    if field == "data_emissao":
        return _date(gold) is not None and _date(gold) == _date(pred)
    if field in ("valor_produtos", "desconto", "valor_total", "quantidade", "valor_unitario"):
        g, p = _num(gold), _num(pred)
        return p is not None and abs(g - p) <= 0.01 + 1e-9
    if field == "tipo_documento":
        return str(gold) == str(pred)
    return _text(gold) == _text(pred)


def naive_equal(gold, pred) -> bool:
    return str(gold) == str(pred) if gold is not None else pred is None


def align(gold: list[dict], pred: list[dict]) -> list[tuple[int, int]]:
    """Pareamento guloso 1-1: valor total igual pesa mais, descrição desempata."""
    pairs = []
    for i, g in enumerate(gold):
        for j, p in enumerate(pred):
            same_val = br_equal("valor_total", g.get("valor_total"), p.get("valor_total"))
            sim = SequenceMatcher(None, _text(g.get("descricao") or ""),
                                  _text(p.get("descricao") or "")).ratio()  # fmt: skip
            score = sim + (1.0 if same_val else 0.0)
            if score >= 0.6:
                pairs.append((score, i, j))
    used_g, used_p, out = set(), set(), []
    for _, i, j in sorted(pairs, reverse=True):
        if i not in used_g and j not in used_p:
            used_g.add(i)
            used_p.add(j)
            out.append((i, j))
    return out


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
    items = defaultdict(lambda: [0, 0, 0])  # campo do item -> [br_ok, naive_ok, total pareados]
    tp = n_gold = n_pred = 0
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
            fields[f][0] += br_equal(f, gb.get(f), p.get(f))
            fields[f][1] += naive_equal(gb.get(f), p.get(f))
            fields[f][2] += 1
        if g.get("avaliar_itens") is False:
            continue
        gi, pi = gb.get("itens") or [], p.get("itens") or []
        pairs = align(gi, pi)
        n_gold += len(gi)
        n_pred += len(pi)
        for i, j in pairs:
            ok_all = True
            for f in ("descricao", "quantidade", "valor_unitario", "valor_total"):
                b = br_equal(f, gi[i].get(f), pi[j].get(f))
                items[f][0] += b
                items[f][1] += naive_equal(gi[i].get(f), pi[j].get(f))
                items[f][2] += 1
                ok_all &= b if f != "descricao" else True
            tp += ok_all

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
    print("\nItens (pareados):")
    print("| Campo do item | Acerto BR | Acerto exato | pares |")
    print("| --- | --- | --- | --- |")
    for f, (b, nv, t) in items.items():
        print(f"| {f} | {b / t:.0%} | {nv / t:.0%} | {t} |")
    prec = tp / n_pred if n_pred else 0
    rec = tp / n_gold if n_gold else 0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0
    print(
        f"\nItens corretos (qtd, unitário e total certos): {tp} de {n_gold} no gabarito, "
        f"{n_pred} previstos → precisão {prec:.0%}, revocação {rec:.0%}, F1 {f1:.0%}"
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
