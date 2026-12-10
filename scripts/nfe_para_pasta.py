"""Monta o conjunto privado de NF-e no formato de pasta (dataset.toml + gabarito.jsonl + docs/).

    python scripts/nfe_para_pasta.py
    br-extract-eval check data/private/nfe/conjunto
    br-extract-eval run --model qwen-hf --dataset data/private/nfe/conjunto

Lê os gabaritos revisados de data/private/nfe/gold/ e as páginas de data/private/nfe/pages300/.
Tudo fica em data/private/ (fora do git). Mesmas regras de avaliação da fase 2:
- páginas com status "excluido" ficam de fora;
- página de continuação só avalia tipo_documento e os itens;
- desconto zero vale como desconto ausente;
- um item conta como correto com quantidade, valor unitário e valor total certos;
- páginas marcadas com avaliar_itens = false não avaliam a lista de itens.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).parent))

from nfe_preanotar import PROMPT, SCHEMA  # noqa: E402

BASE = ROOT / "data/private/nfe"
OUT = BASE / "conjunto"

HEADER = {
    "tipo_documento": "enum", "chave_acesso": "chave_nfe", "numero": "inteiro",
    "serie": "inteiro", "data_emissao": "data", "emitente_cnpj": "cnpj",
    "emitente_razao_social": "texto", "destinatario_documento": "cpf_cnpj",
    "valor_produtos": "moeda", "desconto": "moeda", "valor_total": "moeda",
}  # fmt: skip
ITEM = {
    "descricao": "texto", "quantidade": "quantidade",
    "valor_unitario": "moeda", "valor_total": "moeda",
}  # fmt: skip


def toml_str(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def dataset_toml() -> str:
    props = SCHEMA["properties"]
    lines = [
        "# Gerado por scripts/nfe_para_pasta.py: NF-e e NFC-e reais, só local.",
        'nome = "nfe-privada"',
        f"prompt = {toml_str(PROMPT)}",
        "",
        "[leitura]",
        "lado_max = 2000",
        "ids_anonimos = true",
        "",
        "[gabarito]",
        'arquivo = "gabarito.jsonl"',
        "",
        "[tipos.nfe.campos]",
    ]
    for name, kind in HEADER.items():
        parts = [f"tipo = {toml_str(kind)}"]
        if desc := props[name].get("description"):
            parts.append(f"descricao = {toml_str(desc)}")
        if "enum" in props[name]:
            parts.append(f"valores = {json.dumps(props[name]['enum'], ensure_ascii=False)}")
        if name == "desconto":
            parts.append("zero_e_vazio = true")
        lines.append(f"{name} = {{ {', '.join(parts)} }}")
    subs = ", ".join(f"{k} = {toml_str(v)}" for k, v in ITEM.items())
    lines += [
        "",
        "[tipos.nfe.campos.itens]",
        'tipo = "lista"',
        f"descricao = {toml_str(props['itens']['description'])}",
        'chaves = ["valor_total"]',
        'texto = "descricao"',
        'obrigatorios = ["quantidade", "valor_unitario", "valor_total"]',
        f"subcampos = {{ {subs} }}",
    ]
    return "\n".join(lines) + "\n"


def image_for(stem: str) -> Path:
    cands = sorted(p for p in (BASE / "pages300").iterdir() if p.stem == stem)
    if not cands:
        raise FileNotFoundError(stem)
    return cands[0]


def main() -> None:
    golds = [json.loads(f.read_text()) for f in sorted((BASE / "gold").glob("*.json"))]
    golds = [g for g in golds if g["status"] != "excluido"]
    docs = OUT / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    rows = []
    for g in golds:
        stem, gb = g["pagina"], g["gabarito"]
        img = image_for(stem)
        link = docs / img.name
        if not link.exists():
            link.symlink_to(os.path.relpath(img, docs))
        ignore = []
        if gb.get("tipo_documento") == "continuacao":
            ignore += [f for f in HEADER if f != "tipo_documento"]
        if g.get("avaliar_itens") is False:
            ignore.append("itens")
        row = {
            "id": stem,
            "tipo": "nfe",
            "arquivo": f"docs/{img.name}",
            "gabarito": {k: gb.get(k) for k in [*HEADER, "itens"]},
        }
        if ignore:
            row["ignorar"] = ignore
        rows.append(row)
    (OUT / "dataset.toml").write_text(dataset_toml(), encoding="utf-8")
    (OUT / "gabarito.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8"
    )
    print(f"{len(rows)} páginas → {OUT}")


if __name__ == "__main__":
    main()
