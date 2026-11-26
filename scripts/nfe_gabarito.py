"""Gabarito verificado por construção para as NF-e privadas.

    python scripts/nfe_gabarito.py

Lê o código de barras do DANFE (Code 128) e o QR code da NFC-e em páginas a 300 dpi,
aceita só chaves com dígito verificador válido e deriva da chave: CNPJ do emitente,
número, série, modelo (55 = NF-e, 65 = NFC-e) e ano/mês de emissão. Esses campos não
dependem de nenhum modelo. Itens e valores continuam vindo da revisão manual.

Saídas em data/private/nfe/ (fora do git): gabarito_auto.json e revisao.csv atualizada.
"""

from __future__ import annotations

import csv
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from br_extract_eval.comparators import chave_nfe  # noqa: E402

BASE = ROOT / "data/private/nfe"
ORIG, PAGES300, PRE = BASE / "orig", BASE / "pages300", BASE / "pre"
MODELO = {"55": "NF-e", "65": "NFC-e"}


def render_300() -> list[Path]:
    PAGES300.mkdir(parents=True, exist_ok=True)
    for f in sorted(ORIG.iterdir()):
        suf = f.suffix.lower()
        if suf == ".pdf" and not list(PAGES300.glob(f"{f.stem}-*.png")):
            subprocess.run(
                ["pdftoppm", "-r", "300", "-png", str(f), str(PAGES300 / f.stem)],
                check=False,
                capture_output=True,
            )
        elif suf in (".jpg", ".jpeg", ".png") and not (PAGES300 / f.name).exists():
            (PAGES300 / f.name).write_bytes(f.read_bytes())
    return sorted(p for p in PAGES300.iterdir() if p.is_file())


def decode_keys(path: Path) -> list[tuple[str, str]]:
    """[(formato, chave)] lidos de códigos de barras/QR, só chaves com DV válido."""
    import zxingcpp
    from PIL import Image, ImageOps

    Image.MAX_IMAGE_PIXELS = None  # páginas a 300 dpi passam do limite padrão
    try:
        im = Image.open(path)
        im.load()
    except Exception:
        return []
    gray = ImageOps.grayscale(im)
    variants = [im, gray, ImageOps.autocontrast(gray)]
    if im.width < 2000:
        variants.append(im.resize((im.width * 2, im.height * 2)))
    for v in variants:
        keys = set()
        for r in zxingcpp.read_barcodes(v, try_rotate=True, try_downscale=True):
            for d in re.findall(r"\d{44}", re.sub(r"\D", " ", r.text or "").replace(" ", "")):
                if chave_nfe.is_valid(d):
                    keys.add((r.format.name, d))
        if keys:
            return sorted(keys)
    return []


def gold_from_key(chave: str) -> dict:
    info = chave_nfe.parse(chave)
    return {
        "chave_acesso": chave,
        "emitente_cnpj": info.cnpj,
        "numero": str(info.numero),
        "serie": str(info.serie),
        "tipo_documento": MODELO.get(info.modelo, f"modelo {info.modelo}"),
        "ano_mes_emissao": f"20{info.aamm[:2]}-{info.aamm[2:]}",
    }


def main():
    gab: dict[str, dict] = {}
    for p in render_300():
        keys = decode_keys(p)
        chaves = sorted({k for _, k in keys})
        if len(chaves) == 1:
            gab[p.stem] = gold_from_key(chaves[0]) | {"fonte": sorted({f for f, _ in keys})}
        elif len(chaves) > 1:
            print(f"mais de uma chave, ignorada: {p.name}")
    (BASE / "gabarito_auto.json").write_text(
        json.dumps(gab, ensure_ascii=False, indent=1), encoding="utf-8"
    )

    # Compara com a pré-anotação: quanto o modelo grande acerta nesses campos.
    campos = ["chave_acesso", "emitente_cnpj", "numero", "serie", "tipo_documento"]
    acertos = {c: [0, 0] for c in campos}
    rows = []
    for stem, g in gab.items():
        f = PRE / f"{stem}.json"
        s = (json.loads(f.read_text()).get("saida") or {}) if f.exists() else {}
        errados = []
        for c in campos:
            pred = s.get(c)
            ok = (
                re.sub(r"\D", "", str(pred or "")).lstrip("0") == str(g[c]).lstrip("0")
                if c != "tipo_documento"
                else pred == g[c]
            )
            acertos[c][0] += ok
            acertos[c][1] += 1
            if not ok:
                errados.append(c)
        rows.append((stem, ";".join(errados)))
    print(f"Páginas com gabarito automático: {len(gab)}")
    for c, (a, n) in acertos.items():
        print(f"  {c:<16} modelo acertou {a}/{n} ({a / n:.0%})" if n else c)

    # Marca na planilha de revisão quais páginas já têm cabeçalho verificado.
    csv_path = BASE / "revisao.csv"
    if csv_path.exists():
        with open(csv_path, encoding="utf-8") as fh:
            data = list(csv.DictReader(fh))
        err = dict(rows)
        for r in data:
            stem = Path(r["pagina"]).stem
            r["cabecalho_por_codigo"] = "sim" if stem in gab else ""
            r["modelo_errou"] = err.get(stem, "")
        with open(csv_path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)
        print(f"Planilha atualizada: {csv_path}")


if __name__ == "__main__":
    main()
