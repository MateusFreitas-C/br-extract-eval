"""Gera os documentos fictícios deste exemplo (3 cupons de posto de combustível).

    python examples/minimo/gerar.py

Todos os dados são inventados; os CNPJs só têm dígito verificador válido. O terceiro cupom é um
PDF de duas páginas, para exercitar a leitura de várias páginas.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
DOCS = HERE / "docs"

CUPONS = [
    {
        "id": "posto-a",
        "emitente": "AUTO POSTO ESTRELA DO SUL LTDA",
        "cnpj": "11.222.333/0001-81",
        "data": "03/11/2026 08:14",
        "placa": "BRA2E19",
        "itens": [("GASOLINA COMUM", "20,000", "6,19", "123,80")],
        "total": "123,80",
        "pagamento": "Cartao de debito",
    },
    {
        "id": "posto-b",
        "emitente": "COMERCIAL DE COMBUSTIVEIS RIO AZUL",
        "cnpj": "44.333.222/0001-00",
        "data": "15/11/2026 19:02",
        "placa": "RIO-4521",
        "itens": [
            ("ETANOL HIDRATADO", "30,500", "4,29", "130,85"),
            ("ADITIVO RADIADOR 1L", "1,000", "24,90", "24,90"),
        ],
        "total": "155,75",
        "pagamento": "Dinheiro; PIX",
    },
    {
        "id": "posto-c",
        "emitente": "POSTO E CONVENIENCIA BOA VIAGEM",
        "cnpj": "55.666.777/0001-81",
        "data": "28/11/2026 12:40",
        "placa": "QWE1J23",
        "itens": [
            ("DIESEL S10", "45,000", "6,05", "272,25"),
            ("AGUA MINERAL 500ML", "2,000", "3,50", "7,00"),
            ("OLEO MOTOR 15W40 1L", "1,000", "39,90", "39,90"),
        ],
        "total": "319,15",
        "pagamento": "Cartao de credito",
    },
]


def _font(size: int) -> ImageFont.ImageFont:
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 10.1
        return ImageFont.load_default()


def _page(lines: list[str]) -> Image.Image:
    img = Image.new("RGB", (620, 60 + 34 * len(lines)), "white")
    draw = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        draw.text((30, 30 + 34 * i), line, fill="black", font=_font(22))
    return img


def header(c: dict) -> list[str]:
    return [
        c["emitente"],
        f"CNPJ: {c['cnpj']}",
        "DOCUMENTO AUXILIAR DA NOTA FISCAL DE CONSUMIDOR ELETRONICA",
        f"Emissao: {c['data']}",
        f"Placa: {c['placa']}",
        "-" * 44,
        "DESCRICAO            QTD     UNIT    TOTAL",
        *(f"{d:<20} {q:>7} {u:>6} {t:>8}" for d, q, u, t in c["itens"]),
    ]


def footer(c: dict) -> list[str]:
    return ["-" * 44, f"VALOR TOTAL R$ {c['total']}", f"FORMA DE PAGAMENTO: {c['pagamento']}"]


def main() -> None:
    DOCS.mkdir(exist_ok=True)
    a, b, c = CUPONS
    _page(header(a) + footer(a)).save(DOCS / "posto-a.png")
    _page(header(b) + footer(b)).save(DOCS / "posto-b.jpg", quality=90)
    p1, p2 = _page(header(c)), _page([*footer(c), "Pagina 2 de 2"])
    p1.save(DOCS / "posto-c.pdf", save_all=True, append_images=[p2])


if __name__ == "__main__":
    main()
