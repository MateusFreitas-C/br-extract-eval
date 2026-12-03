"""Fase 3: revisão de 50 gabaritos do br-doc-extraction (25 CNH e 25 RG do teste).

    python scripts/fase3_revisao.py amostra --out DIR   # exporta imagens e gabaritos da amostra
    python scripts/fase3_revisao.py aplicar             # aceitas → data/corrections/br-doc.json

Fluxo: as divergências entre imagem e gabarito vão para data/corrections/revisao-br-doc.csv,
com a coluna `decisao` em branco. Quem valida preenche `sim` ou `nao`; `aplicar` grava as
aceitas e calcula a taxa de erro do gabarito na amostra.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from br_extract_eval.datasets import load_dataset  # noqa: E402
from br_extract_eval.datasets.corrections import Correction, save_corrections  # noqa: E402
from br_extract_eval.models._common import image_mime  # noqa: E402
from br_extract_eval.stats import bootstrap_ci  # noqa: E402

PER_TYPE = {"cnh": 25, "rg": 25}
SEED = 20261202
CSV = ROOT / "data/corrections/revisao-br-doc.csv"
JSON = ROOT / "data/corrections/br-doc.json"
COLUMNS = ["doc_id", "campo", "gabarito", "proposto", "confianca", "motivo", "decisao"]


def sample():
    by_type = defaultdict(list)
    for doc in load_dataset("br-doc", "test"):
        if doc.doc_type in PER_TYPE:
            by_type[doc.doc_type].append(doc)
    rng = random.Random(SEED)
    chosen = []
    for t, n in PER_TYPE.items():
        chosen += sorted(rng.sample(by_type[t], n), key=lambda d: d.id)
    return chosen


def cmd_amostra(args):
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    index = []
    for doc in sample():
        ext = image_mime(doc.image).split("/")[1]
        img = out / f"{doc.id}.{ext}"
        img.write_bytes(doc.image)
        fields = {
            k: {"descricao": v.get("description", ""), "gabarito": doc.expected.get(k)}
            for k, v in doc.schema["properties"].items()
        }
        index.append({"id": doc.id, "tipo": doc.doc_type, "imagem": str(img), "campos": fields})
    (out / "amostra.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    n_fields = sum(len(d["campos"]) for d in index)
    print(f"{len(index)} documentos, {n_fields} campos → {out}")


def cmd_aplicar(args):
    docs = {d.id: d for d in sample()}
    n_fields = sum(len(d.schema["properties"]) for d in docs.values())
    with CSV.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    pending = [r for r in rows if r["decisao"].strip().lower() not in ("sim", "nao", "não")]
    if pending:
        sys.exit(f"{len(pending)} linhas sem decisão (sim/nao) em {CSV.relative_to(ROOT)}.")
    accepted = [r for r in rows if r["decisao"].strip().lower() == "sim"]
    corrections = []
    for r in accepted:
        doc = docs[r["doc_id"]]
        before = doc.expected.get(r["campo"])
        corrections.append(
            Correction(
                doc_id=r["doc_id"],
                field=r["campo"],
                before=before,
                after=None if r["proposto"] == "" else r["proposto"],
                reason=r["motivo"],
            )
        )
    save_corrections(JSON, corrections)

    wrong_by_doc: dict[str, int] = {}
    for c in corrections:
        wrong_by_doc[c.doc_id] = wrong_by_doc.get(c.doc_id, 0) + 1
    per_doc = [(len(d.schema["properties"]) - wrong_by_doc.get(i, 0), len(d.schema["properties"]))
               for i, d in docs.items()]  # fmt: skip
    ok, total = sum(c for c, _ in per_doc), sum(t for _, t in per_doc)
    lo, hi = bootstrap_ci(per_doc, seed=SEED)
    dst = JSON.relative_to(ROOT)
    print(f"{len(rows)} divergências apontadas, {len(corrections)} aceitas → {dst}")
    print(
        f"Campos do gabarito errados: {total - ok} de {n_fields} "
        f"({1 - ok / total:.1%}, IC 95% {1 - hi:.1%}–{1 - lo:.1%})"
    )
    print(f"Documentos com ao menos um erro: {len(wrong_by_doc)} de {len(docs)}")
    by_type = defaultdict(lambda: [0, 0])
    for i, d in docs.items():
        by_type[d.doc_type][0] += wrong_by_doc.get(i, 0)
        by_type[d.doc_type][1] += len(d.schema["properties"])
    for t, (w, n) in by_type.items():
        print(f"  {t}: {w} de {n} campos ({w / n:.1%})")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("amostra")
    a.add_argument("--out", type=Path, required=True)
    sub.add_parser("aplicar")
    args = p.parse_args()
    {"amostra": cmd_amostra, "aplicar": cmd_aplicar}[args.cmd](args)


if __name__ == "__main__":
    main()
