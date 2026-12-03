"""Adaptadores de datasets: cada um entrega Document(id, tipo, imagem, schema, gabarito)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .base import Document

DATASETS = ("br-doc",)
DEFAULT_DIRS = {"br-doc": Path("data/raw/br-doc-extraction")}


class DatasetNotFoundError(FileNotFoundError):
    pass


@dataclass(frozen=True)
class DatasetSpec:
    """Qual dataset, qual split e de onde ele é lido."""

    name: str
    split: str
    path: Path


def resolve_dataset(name: str, split: str, data_dir: str | Path | None = None) -> DatasetSpec:
    if name not in DATASETS:
        raise ValueError(f"Dataset desconhecido: {name!r}. Disponíveis: {', '.join(DATASETS)}.")
    base = Path(data_dir) if data_dir is not None else DEFAULT_DIRS[name]
    path = base / "data" / f"{split}-00000-of-00001.parquet"
    if not path.is_file():
        raise DatasetNotFoundError(f"{path} não encontrado. Ver data/README.md para baixar.")
    return DatasetSpec(name=name, split=split, path=path)


def load_dataset(
    name: str, split: str, *, data_dir: str | Path | None = None, limit: int | None = None
) -> list[Document]:
    from . import br_doc

    spec = resolve_dataset(name, split, data_dir)
    return list(br_doc.load(spec.path, limit=limit))


__all__ = [
    "DATASETS",
    "DatasetNotFoundError",
    "DatasetSpec",
    "Document",
    "load_dataset",
    "resolve_dataset",
]
