import pytest

from br_extract_eval.datasets.base import Document, Pages

pytest.importorskip("pypdfium2")
Image = pytest.importorskip("PIL.Image")

from br_extract_eval.datasets.pdf import load_pages, page_count, render_pdf  # noqa: E402


def make_pdf(path, n):
    pages = [Image.new("RGB", (200, 280), (255, 255 - 40 * i, 255)) for i in range(n)]
    pages[0].save(path, save_all=True, append_images=pages[1:])
    return path


def test_render_pdf_pages_as_jpeg(tmp_path):
    pdf = make_pdf(tmp_path / "a.pdf", 3)
    pages = render_pdf(pdf, dpi=72)
    assert len(pages) == 3 and pages.total == 3 and not pages.truncated
    assert all(p.startswith(b"\xff\xd8\xff") for p in pages)


def test_max_pages_cuts_and_keeps_total(tmp_path):
    pdf = make_pdf(tmp_path / "a.pdf", 4)
    png = tmp_path / "b.png"
    Image.new("RGB", (10, 10)).save(png)
    pages = load_pages([png, pdf], dpi=50, max_pages=2)
    assert len(pages) == 2 and pages.total == 5 and pages.truncated
    assert pages[0] == png.read_bytes()
    assert page_count([png, pdf]) == 5
    assert len(load_pages([pdf, png], dpi=50, max_pages=4)) == 4


def test_unsupported_file(tmp_path):
    f = tmp_path / "a.docx"
    f.write_bytes(b"x")
    with pytest.raises(ValueError, match="não suportado"):
        load_pages([f])


def test_document_pages_are_lazy():
    calls = []

    def source():
        calls.append(1)
        return Pages([b"a", b"b"], total=3)

    doc = Document("d", "t", source, {}, {})
    assert not calls
    assert doc.pages.truncated and doc.image == b"a"
    assert Document("d", "t", b"x", {}, {}).pages == (b"x",)
