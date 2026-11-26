"""Pré-anotação das NF-e privadas, com checagens automáticas de consistência.

    python scripts/nfe_preanotar.py --model qwen-hf-235b [--limit N]
    python scripts/nfe_preanotar.py --resumo

Entrada: data/private/nfe/orig/ (PDF, JPG). Saída: data/private/nfe/pre/<pagina>.json
e data/private/nfe/revisao.csv. Tudo em data/private/, fora do git.

O gabarito NÃO é a saída do modelo: ela só adianta a digitação. Uma página vira gabarito
depois de passar nas checagens (chave, CNPJ, chave × número/série/CNPJ, soma dos itens)
ou depois de revisada à mão.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from br_extract_eval.comparators import chave_nfe, cnpj  # noqa: E402
from br_extract_eval.env import load_dotenv  # noqa: E402

BASE = ROOT / "data/private/nfe"
ORIG, PAGES, PRE = BASE / "orig", BASE / "pages", BASE / "pre"

_NUM = {"type": ["number", "null"]}
_STR = {"type": ["string", "null"]}

SCHEMA = {
    "type": "object",
    "properties": {
        "tipo_documento": {
            "type": "string",
            "enum": ["NF-e", "NFC-e", "NFS-e", "continuacao", "outro"],
            "description": "DANFE = NF-e; cupom/DANFE NFC-e = NFC-e; 'continuacao' = página que "
            "só continua a lista de itens de outra página",
        },
        "chave_acesso": {**_STR, "description": "44 dígitos, só números"},
        "numero": {**_STR, "description": "Número da nota, sem zeros à esquerda"},
        "serie": {**_STR, "description": "Série, sem zeros à esquerda"},
        "data_emissao": {**_STR, "description": "AAAA-MM-DD"},
        "emitente_cnpj": {**_STR, "description": "CNPJ do emitente, só números"},
        "emitente_razao_social": _STR,
        "destinatario_documento": {**_STR, "description": "CNPJ ou CPF, só números"},
        "valor_produtos": {**_NUM, "description": "Valor total dos produtos (antes de descontos)"},
        "desconto": {**_NUM, "description": "Valor do desconto, se houver"},
        "valor_total": {**_NUM, "description": "Valor total da nota, número com ponto decimal"},
        "itens": {
            "type": "array",
            "description": "Todos os itens visíveis na página, na ordem",
            "items": {
                "type": "object",
                "properties": {
                    "descricao": _STR,
                    "quantidade": _NUM,
                    "valor_unitario": _NUM,
                    "valor_total": _NUM,
                },
                "required": ["descricao", "quantidade", "valor_unitario", "valor_total"],
            },
        },
    },
    "required": [
        "tipo_documento", "chave_acesso", "numero", "serie", "data_emissao", "emitente_cnpj",
        "emitente_razao_social", "destinatario_documento", "valor_produtos", "desconto",
        "valor_total", "itens",
    ],
}  # fmt: skip

PROMPT = """Você está lendo a imagem de um documento fiscal brasileiro (DANFE de NF-e, cupom NFC-e
ou similar). Extraia os campos e responda só com um objeto JSON no schema abaixo.

Regras:
- Copie os valores como estão no documento. Não invente: campo ausente ou ilegível = null.
- chave_acesso, CNPJ e CPF só com dígitos. Datas em AAAA-MM-DD.
- Números com ponto decimal e sem separador de milhar (1.234,56 -> 1234.56).
- itens: todos os itens da tabela de produtos visíveis nesta página.

Schema:
{schema}"""


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def render_pages() -> list[Path]:
    """Renderiza os PDFs (150 dpi) e copia as imagens; ignora arquivos duplicados."""
    PAGES.mkdir(parents=True, exist_ok=True)
    seen: dict[str, str] = {}
    pages: list[Path] = []
    for f in sorted(ORIG.iterdir()):
        if f.suffix.lower() not in (".pdf", ".jpg", ".jpeg", ".png"):
            continue
        h = sha(f)
        if h in seen:
            print(f"duplicado, ignorado: {f.name} (= {seen[h]})")
            continue
        seen[h] = f.name
        if f.suffix.lower() == ".pdf":
            prefix = PAGES / f.stem
            if not list(PAGES.glob(f"{f.stem}-*.png")):
                subprocess.run(
                    ["pdftoppm", "-r", "150", "-png", str(f), str(prefix)],
                    check=False,
                    capture_output=True,
                )
            pages += sorted(PAGES.glob(f"{glob_escape(f.stem)}-*.png"))
        else:
            dst = PAGES / f.name
            if not dst.exists():
                dst.write_bytes(f.read_bytes())
            pages.append(dst)
    return pages


def glob_escape(s: str) -> str:
    return s.replace("[", "[[]").replace("*", "[*]").replace("?", "[?]")


def to_jpeg(path: Path, max_side: int = 2000) -> bytes:
    from PIL import Image

    im = Image.open(path).convert("RGB")
    im.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=90)
    return buf.getvalue()


def _num(v) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def checks(out: dict) -> dict[str, bool | None]:
    """Checagens que não dependem de olhar a imagem. None = não se aplica."""
    c: dict[str, bool | None] = {}
    ch = out.get("chave_acesso")
    c["chave_valida"] = chave_nfe.is_valid(ch) if ch else None
    em = out.get("emitente_cnpj")
    c["cnpj_emitente_valido"] = cnpj.is_valid(em) if em else None
    info = chave_nfe.parse(ch) if c["chave_valida"] else None
    if info:
        c["chave_cnpj_bate"] = cnpj.normalize(em) == info.cnpj if em else None
        n, s = out.get("numero"), out.get("serie")
        c["chave_numero_bate"] = _int(n) == info.numero if n else None
        c["chave_serie_bate"] = _int(s) == info.serie if s else None
    itens = out.get("itens") or []
    # A soma dos itens bate com o valor dos produtos; o total já desconta descontos.
    tot = _num(out.get("valor_produtos"))
    if tot is None:
        tot = _num(out.get("valor_total"))
    vals = [_num(i.get("valor_total")) for i in itens]
    if itens and tot is not None and None not in vals:
        c["soma_itens_bate"] = abs(sum(vals) - tot) <= max(0.05, 0.005 * tot)
    return c


def _int(v) -> int | None:
    d = "".join(ch for ch in str(v) if ch.isdigit())
    return int(d) if d else None


def status(out: dict | None, c: dict) -> str:
    if out is None:
        return "erro_modelo"
    if out.get("tipo_documento") in ("continuacao", "outro", "NFS-e"):
        return "revisar_tipo"
    if not out.get("chave_acesso"):
        return "revisar_sem_chave"
    return "verificado" if all(v is not False for v in c.values()) else "revisar"


def annotate(args):
    from br_extract_eval.models import load_model

    model = load_model(args.model, ROOT / "models.toml")
    prompt = PROMPT.format(schema=json.dumps(SCHEMA, ensure_ascii=False, indent=2))
    PRE.mkdir(parents=True, exist_ok=True)
    pages = render_pages()[: args.limit] if args.limit else render_pages()
    todo = [p for p in pages if args.force or not (PRE / f"{p.stem}.json").exists()]

    def one(p: Path) -> None:
        dst = PRE / f"{p.stem}.json"
        rec: dict = {"pagina": p.name, "modelo": args.model}
        try:
            r = model.extract(to_jpeg(p), SCHEMA, prompt)
            rec |= {"saida": r.output, "latency_s": r.latency_s,
                    "input_tokens": r.input_tokens, "output_tokens": r.output_tokens}  # fmt: skip
        except Exception as e:
            rec |= {"saida": None, "erro": f"{type(e).__name__}: {e}"[:400]}
        rec["checagens"] = checks(rec["saida"] or {})
        rec["status"] = status(rec["saida"], rec["checagens"])
        dst.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"{rec['status']:<18} {p.name}", flush=True)

    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        list(ex.map(one, todo))
    resumo(args)


def resumo(_args):
    from collections import Counter

    recs = [json.loads(f.read_text()) for f in sorted(PRE.glob("*.json"))]
    st = Counter(r["status"] for r in recs)
    falhas = Counter(k for r in recs for k, v in r["checagens"].items() if v is False)
    itens = sum(len((r.get("saida") or {}).get("itens") or []) for r in recs)
    print(f"\n{len(recs)} páginas: {dict(st)}")
    print(f"Checagens que falharam: {dict(falhas)}")
    print(f"Itens extraídos: {itens}")
    with open(BASE / "revisao.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["pagina", "status", "tipo", "falhas", "n_itens", "revisado"])
        for r in recs:
            s = r.get("saida") or {}
            bad = ";".join(k for k, v in r["checagens"].items() if v is False)
            n = len(s.get("itens") or [])
            w.writerow([r["pagina"], r["status"], s.get("tipo_documento"), bad, n, ""])
    print(f"Planilha de revisão: {BASE / 'revisao.csv'}")


def main():
    load_dotenv(ROOT / ".env")
    p = argparse.ArgumentParser()
    p.add_argument("--model")
    p.add_argument("--limit", type=int)
    p.add_argument("--force", action="store_true")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--resumo", action="store_true")
    a = p.parse_args()
    if a.resumo:
        resumo(a)
    elif a.model:
        annotate(a)
    else:
        p.error("use --model ou --resumo")


if __name__ == "__main__":
    main()
