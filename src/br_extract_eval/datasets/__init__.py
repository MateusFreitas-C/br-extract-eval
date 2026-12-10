"""Adaptadores de datasets: cada um entrega Document(id, tipo, páginas, schema, gabarito).

``br-doc`` é o dataset público do Hugging Face. Qualquer outro conjunto é uma pasta com
``dataset.toml`` (ver ``datasets.pasta``): ``--dataset caminho/da/pasta``.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .base import Document, Pages

DATASETS = ("br-doc",)
DEFAULT_DIRS = {"br-doc": Path("data/raw/br-doc-extraction")}


class DatasetNotFoundError(FileNotFoundError):
    pass


@dataclass(frozen=True)
class DatasetSpec:
    """Qual dataset, qual split e de onde ele é lido. ``kind``: ``br-doc`` ou ``pasta``."""

    name: str
    split: str
    path: Path
    kind: str = "br-doc"

    def sha256(self) -> str:
        if self.kind == "pasta":
            from .pasta import fingerprint

            return fingerprint(self.path)
        from ..runner import sha256_file

        return sha256_file(self.path)

    def manifest(self) -> dict[str, Any]:
        """O que vai para o run.json: o relatório relê o dataset por aqui."""
        info: dict[str, Any] = {"name": self.name, "split": self.split}
        if self.kind == "pasta":
            info |= {"kind": "pasta", "path": self.path.as_posix()}
        else:
            info["file"] = self.path.name
        return info | {"sha256": self.sha256()}

    @property
    def run_label(self) -> str:
        """Nome da pasta de saída: ``br-doc-test``, ou o ``nome`` do dataset.toml."""
        return self.name if self.kind == "pasta" else f"{self.name}-{self.split}"


def resolve_dataset(name: str, split: str, data_dir: str | Path | None = None) -> DatasetSpec:
    """``name`` é ``br-doc`` ou o caminho de uma pasta com ``dataset.toml``."""
    from . import pasta

    if name not in DATASETS:
        root = Path(data_dir) if data_dir is not None else Path(name)
        if pasta.is_pasta(root):
            return DatasetSpec(pasta.load_config(root).name, pasta.SPLIT, root, kind="pasta")
        if Path(name).exists() or data_dir is not None:
            raise DatasetNotFoundError(f"{root / pasta.CONFIG} não encontrado.")
        raise ValueError(
            f"Dataset desconhecido: {name!r}. Use {', '.join(DATASETS)} ou o caminho de uma "
            f"pasta com {pasta.CONFIG}."
        )
    base = Path(data_dir) if data_dir is not None else DEFAULT_DIRS[name]
    path = base / "data" / f"{split}-00000-of-00001.parquet"
    if not path.is_file():
        raise DatasetNotFoundError(f"{path} não encontrado. Ver data/README.md para baixar.")
    return DatasetSpec(name=name, split=split, path=path)


def load_spec(spec: DatasetSpec, *, limit: int | None = None) -> list[Document]:
    if spec.kind == "pasta":
        from . import pasta

        return pasta.load(spec.path, limit=limit)
    from . import br_doc

    return list(br_doc.load(spec.path, limit=limit))


def load_dataset(
    name: str, split: str, *, data_dir: str | Path | None = None, limit: int | None = None
) -> list[Document]:
    return load_spec(resolve_dataset(name, split, data_dir), limit=limit)


def dataset_prompt(spec: DatasetSpec) -> str | None:
    """Prompt próprio do dataset (``prompt`` do dataset.toml), se houver."""
    if spec.kind != "pasta":
        return None
    from .pasta import load_config

    return load_config(spec.path).prompt


__all__ = [
    "DATASETS",
    "DatasetNotFoundError",
    "DatasetSpec",
    "Document",
    "Pages",
    "dataset_prompt",
    "load_dataset",
    "load_spec",
    "resolve_dataset",
]
