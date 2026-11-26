"""Runner: schema + gabarito + modelo → resultados por documento (semana 3)."""

from __future__ import annotations

from pathlib import Path

from .models import ExtractionModel


def run(model: ExtractionModel, dataset: Path, out_dir: Path) -> Path:
    """Roda o modelo em cada documento e grava saídas, custo e latência em out_dir."""
    raise NotImplementedError
