"""Alinhamento determinístico de listas (ex.: itens de nota) antes da pontuação.

Cada par (item do gabarito, item previsto) recebe uma nota: +1 para cada campo-chave igual pelo
comparador do seu tipo (chaves vazias no gabarito não contam) e, se houver ``text_key``, a
similaridade das descrições normalizadas (0 a 1). Os pares com nota >= ``threshold`` são
escolhidos de forma gulosa, 1-1, do maior para o menor. Empates (comuns em notas com itens
repetidos) vão para o par mais próximo em posição, |i - j|, porque o modelo costuma listar os
itens na ordem da nota; depois, para o menor índice. O resultado não depende de LLM nem da ordem
de hash.

Item do gabarito sem par = omitido; item previsto sem par = inventado.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Any

from .comparators import compare, is_empty, normalize_text


@dataclass(frozen=True)
class Alignment:
    pairs: list[tuple[int, int, float]]
    omitted: list[int]
    invented: list[int]


def pair_score(
    expected: Mapping[str, Any],
    predicted: Mapping[str, Any],
    *,
    keys: Mapping[str, str],
    text_key: str | None = None,
) -> float:
    score = 0.0
    for name, kind in keys.items():
        g = expected.get(name)
        if not is_empty(g) and compare(kind, g, predicted.get(name)).ok:
            score += 1.0
    if text_key is not None:
        g = normalize_text(expected.get(text_key) or "")
        p = normalize_text(predicted.get(text_key) or "")
        if g or p:
            score += SequenceMatcher(None, g, p).ratio()
    return score


def align(
    expected: Sequence[Mapping[str, Any]],
    predicted: Sequence[Mapping[str, Any]],
    *,
    keys: Mapping[str, str] | None = None,
    text_key: str | None = None,
    threshold: float = 0.6,
) -> Alignment:
    keys = keys or {}
    if not keys and text_key is None:
        raise ValueError("align precisa de keys, text_key ou os dois")
    candidates = []
    for i, e in enumerate(expected):
        for j, p in enumerate(predicted):
            s = pair_score(e, p, keys=keys, text_key=text_key)
            if s >= threshold:
                candidates.append((-s, abs(i - j), i, j))
    candidates.sort()
    used_e: set[int] = set()
    used_p: set[int] = set()
    pairs = []
    for neg_s, _, i, j in candidates:
        if i not in used_e and j not in used_p:
            used_e.add(i)
            used_p.add(j)
            pairs.append((i, j, -neg_s))
    pairs.sort(key=lambda t: t[0])
    return Alignment(
        pairs=pairs,
        omitted=[i for i in range(len(expected)) if i not in used_e],
        invented=[j for j in range(len(predicted)) if j not in used_p],
    )


@dataclass
class ItemScores:
    """Contagens de uma ou mais listas alinhadas; ``+=`` acumula entre documentos."""

    n_expected: int = 0
    n_predicted: int = 0
    correct: int = 0  # itens pareados com todos os campos obrigatórios certos
    per_field: dict[str, list[int]] = field(default_factory=dict)  # campo -> [certos, pares]

    @property
    def precision(self) -> float:
        return self.correct / self.n_predicted if self.n_predicted else 0.0

    @property
    def recall(self) -> float:
        return self.correct / self.n_expected if self.n_expected else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if p + r else 0.0

    def __iadd__(self, other: ItemScores) -> ItemScores:
        self.n_expected += other.n_expected
        self.n_predicted += other.n_predicted
        self.correct += other.correct
        for f, (ok, n) in other.per_field.items():
            acc = self.per_field.setdefault(f, [0, 0])
            acc[0] += ok
            acc[1] += n
        return self


def item_scores(
    expected: Sequence[Mapping[str, Any]],
    predicted: Sequence[Mapping[str, Any]],
    alignment: Alignment,
    *,
    fields: Mapping[str, str],
    required: Iterable[str] | None = None,
) -> ItemScores:
    """Acerto por campo dos pares e itens inteiros corretos (precisão, revocação, F1).

    ``required``: campos que precisam estar certos para o item contar como correto
    (padrão: todos de ``fields``).
    """
    req = set(fields if required is None else required)
    scores = ItemScores(n_expected=len(expected), n_predicted=len(predicted))
    for f in fields:
        scores.per_field[f] = [0, 0]
    for i, j, _ in alignment.pairs:
        all_ok = True
        for f, kind in fields.items():
            ok = compare(kind, expected[i].get(f), predicted[j].get(f)).ok
            scores.per_field[f][0] += ok
            scores.per_field[f][1] += 1
            if f in req and not ok:
                all_ok = False
        scores.correct += all_ok
    return scores
