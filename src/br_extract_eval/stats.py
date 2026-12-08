"""Estatística sem dependências: IC por bootstrap de documentos e percentis."""

from __future__ import annotations

import random
from collections.abc import Sequence


def percentile(values: Sequence[float], q: float) -> float:
    """Percentil com interpolação linear (o mesmo critério do numpy por padrão)."""
    if not values:
        raise ValueError("percentile de lista vazia")
    xs = sorted(values)
    pos = (len(xs) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def bootstrap_ci(
    per_doc: Sequence[tuple[int, int]],
    *,
    strata: Sequence[str] | None = None,
    n_boot: int = 1000,
    seed: int = 20261202,
    level: float = 0.95,
) -> tuple[float, float]:
    """IC da taxa de acerto, reamostrando documentos com reposição.

    `per_doc` tem um par (acertos, total) por documento. Reamostrar o documento inteiro, e não
    o campo, respeita a correlação entre campos da mesma imagem: uma foto ruim derruba vários.
    Com `strata` (um rótulo por documento, ex.: o tipo), a reamostragem é feita dentro de cada
    estrato, mantendo o tamanho de cada um.
    """
    labels = list(strata) if strata is not None else [""] * len(per_doc)
    if len(labels) != len(per_doc):
        raise ValueError("strata precisa ter um rótulo por documento")
    groups: dict[str, list[tuple[int, int]]] = {}
    for (c, t), label in zip(per_doc, labels, strict=True):
        if t > 0:
            groups.setdefault(label, []).append((c, t))
    if not groups:
        return (float("nan"), float("nan"))
    rng = random.Random(seed)
    rates = []
    for _ in range(n_boot):
        c = t = 0
        for docs in groups.values():
            n = len(docs)
            for _ in range(n):
                dc, dt = docs[rng.randrange(n)]
                c += dc
                t += dt
        rates.append(c / t)
    alpha = (1 - level) / 2
    return (percentile(rates, alpha), percentile(rates, 1 - alpha))


def paired_bootstrap_diff(
    per_doc: Sequence[tuple[int, int, int]],
    *,
    strata: Sequence[str] | None = None,
    n_boot: int = 1000,
    seed: int = 20261202,
    level: float = 0.95,
) -> tuple[float, float]:
    """IC da diferença de taxa de acerto B − A entre duas rodadas nos mesmos documentos.

    `per_doc` tem (acertos em A, acertos em B, total) por documento. Cada reamostragem sorteia
    o documento uma vez e usa o resultado dos dois lados, então a dificuldade do documento se
    cancela: sobra só o que muda entre as rodadas. É bem mais estreito que comparar o IC de
    cada rodada isolada. `strata` funciona como em `bootstrap_ci`.
    """
    labels = list(strata) if strata is not None else [""] * len(per_doc)
    if len(labels) != len(per_doc):
        raise ValueError("strata precisa ter um rótulo por documento")
    groups: dict[str, list[tuple[int, int, int]]] = {}
    for (ca, cb, t), label in zip(per_doc, labels, strict=True):
        if t > 0:
            groups.setdefault(label, []).append((ca, cb, t))
    if not groups:
        return (float("nan"), float("nan"))
    rng = random.Random(seed)
    diffs = []
    for _ in range(n_boot):
        ca = cb = t = 0
        for docs in groups.values():
            n = len(docs)
            for _ in range(n):
                da, db, dt = docs[rng.randrange(n)]
                ca += da
                cb += db
                t += dt
        diffs.append((cb - ca) / t)
    alpha = (1 - level) / 2
    return (percentile(diffs, alpha), percentile(diffs, 1 - alpha))
