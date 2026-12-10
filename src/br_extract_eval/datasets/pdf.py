"""Páginas de um documento a partir de arquivos: imagens passam direto, PDF vira JPEG por página.

    pip install "br-extract-eval[pdf]"

O PDF é renderizado com o pypdfium2 (sem dependência de sistema). Não usa a camada de texto: muito
PDF escaneado ou com fonte embutida sem mapeamento devolve texto corrompido, e o que se avalia é a
leitura do modelo sobre a imagem.
"""

from __future__ import annotations

import io
from collections.abc import Sequence
from pathlib import Path

from .base import Pages

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
SUFFIXES = IMAGE_SUFFIXES | {".pdf"}
DEFAULT_DPI = 150


def _pdfium():
    try:
        import pypdfium2 as pdfium
    except ImportError as e:  # pragma: no cover - depende do extra instalado
        raise ImportError("PDF precisa do extra: pip install 'br-extract-eval[pdf]'") from e
    return pdfium


def pdf_page_count(path: str | Path) -> int:
    pdf = _pdfium().PdfDocument(str(path))
    try:
        return len(pdf)
    finally:
        pdf.close()


def _jpeg(img, max_side: int | None, quality: int) -> bytes:
    if max_side:
        img.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "JPEG", quality=quality)
    return buf.getvalue()


def shrink_image(data: bytes, max_side: int, quality: int = 90) -> bytes:
    """Imagem com o maior lado limitado a ``max_side``, em JPEG; menor que isso, passa direto."""
    from PIL import Image

    img = Image.open(io.BytesIO(data))
    if max(img.size) <= max_side:
        return data
    return _jpeg(img, max_side, quality)


def render_pdf(
    path: str | Path,
    *,
    dpi: int = DEFAULT_DPI,
    max_pages: int | None = None,
    max_side: int | None = None,
    quality: int = 85,
) -> Pages:
    """Cada página do PDF como JPEG, até ``max_pages``, com o maior lado até ``max_side``."""
    pdf = _pdfium().PdfDocument(str(path))
    try:
        total = len(pdf)
        n = total if max_pages is None else min(total, max_pages)
        out = []
        for i in range(n):
            page = pdf[i]
            try:
                img = page.render(scale=dpi / 72).to_pil()
            finally:
                page.close()
            out.append(_jpeg(img, max_side, quality))
        return Pages(out, total=total)
    finally:
        pdf.close()


def load_pages(
    paths: Sequence[str | Path],
    *,
    dpi: int = DEFAULT_DPI,
    max_pages: int | None = None,
    max_side: int | None = None,
) -> Pages:
    """Páginas de um ou mais arquivos, na ordem dada. ``max_pages`` vale para o documento todo;
    ``max_side`` reduz imagens grandes (e páginas de PDF) para JPEG com o maior lado até ele."""
    pages: list[bytes] = []
    total = 0
    for p in map(Path, paths):
        suffix = p.suffix.lower()
        if suffix not in SUFFIXES:
            raise ValueError(f"{p.name}: formato não suportado (aceitos: {sorted(SUFFIXES)})")
        room = None if max_pages is None else max(0, max_pages - len(pages))
        if suffix == ".pdf":
            if room == 0:
                total += pdf_page_count(p)
                continue
            got = render_pdf(p, dpi=dpi, max_pages=room, max_side=max_side)
            pages.extend(got)
            total += got.total
        else:
            total += 1
            if room != 0:
                data = p.read_bytes()
                pages.append(shrink_image(data, max_side) if max_side else data)
    if not pages:
        raise ValueError(f"nenhuma página lida de {[Path(p).name for p in paths]}")
    return Pages(pages, total=total)


def page_count(paths: Sequence[str | Path]) -> int:
    """Total de páginas sem renderizar."""
    return sum(pdf_page_count(p) if Path(p).suffix.lower() == ".pdf" else 1 for p in paths)
