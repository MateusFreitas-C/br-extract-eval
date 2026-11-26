"""Relatório por campo e por tipo de documento, com custo, latência e IC por bootstrap."""

from __future__ import annotations

from pathlib import Path


def build_report(results_dir: Path) -> dict:
    raise NotImplementedError


def regress(baseline: Path, current: Path, max_drop: float) -> bool:
    """Modo de regressão para CI: False se algum campo cair mais que max_drop (semana 4)."""
    raise NotImplementedError
