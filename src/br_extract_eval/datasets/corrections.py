"""Correções revisadas do gabarito, aplicadas na hora da avaliação.

Cada correção guarda o valor de antes. Se o gabarito do dataset não tiver esse valor, a
correção não é aplicada em silêncio: `apply_corrections` levanta CorrectionMismatchError.
Isso pega dataset trocado, ids que mudaram e correções duplicadas.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

from .base import Document


class CorrectionMismatchError(ValueError):
    pass


@dataclass(frozen=True)
class Correction:
    doc_id: str
    field: str
    before: Any
    after: Any
    reason: str = ""


def load_corrections(path: str | Path) -> list[Correction]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return [Correction(**c) for c in data["corrections"]]


def save_corrections(path: str | Path, corrections: Iterable[Correction]) -> None:
    items = sorted((asdict(c) for c in corrections), key=lambda c: (c["doc_id"], c["field"]))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(
        json.dumps({"corrections": items}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def apply_corrections(
    docs: Iterable[Document], corrections: Iterable[Correction]
) -> list[Document]:
    """Devolve os documentos com o gabarito corrigido; os demais passam sem mudança."""
    by_doc: dict[str, list[Correction]] = {}
    for c in corrections:
        by_doc.setdefault(c.doc_id, []).append(c)
    out = []
    for doc in docs:
        fixes = by_doc.pop(doc.id, [])
        if not fixes:
            out.append(doc)
            continue
        expected = dict(doc.expected)
        for c in fixes:
            if expected.get(c.field) != c.before:
                raise CorrectionMismatchError(
                    f"{doc.id}.{c.field}: gabarito tem {expected.get(c.field)!r}, "
                    f"a correção esperava {c.before!r}."
                )
            expected[c.field] = c.after
        out.append(replace(doc, expected=expected))
    return out


def count_applicable(docs: Iterable[Document], corrections: Iterable[Correction]) -> int:
    ids = {d.id for d in docs}
    return sum(c.doc_id in ids for c in corrections)
