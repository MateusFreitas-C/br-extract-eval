import pytest

from br_extract_eval.align import ItemScores, align, item_scores

KEYS = {"valor_total": "moeda"}
FIELDS = {"descricao": "texto", "quantidade": "quantidade", "valor_total": "moeda"}

GOLD = [
    {"descricao": "Pão francês", "quantidade": 2, "valor_total": 3.5},
    {"descricao": "Leite integral", "quantidade": 1, "valor_total": 5.0},
    {"descricao": "Café 500g", "quantidade": 1, "valor_total": 18.9},
]


def test_listas_vazias():
    al = align([], [], keys=KEYS)
    assert (al.pairs, al.omitted, al.invented) == ([], [], [])
    sc = item_scores([], [], al, fields=FIELDS)
    assert (sc.precision, sc.recall, sc.f1) == (0.0, 0.0, 0.0)


def test_ordem_trocada_e_formato():
    pred = [
        {"descricao": "CAFE 500G", "quantidade": "1,000", "valor_total": "18,90"},
        {"descricao": "PAO FRANCES", "quantidade": "2.000", "valor_total": "3,50"},
        {"descricao": "LEITE INTEGRAL", "quantidade": 1, "valor_total": "R$ 5,00"},
    ]
    al = align(GOLD, pred, keys=KEYS, text_key="descricao")
    assert [(i, j) for i, j, _ in al.pairs] == [(0, 1), (1, 2), (2, 0)]
    sc = item_scores(GOLD, pred, al, fields=FIELDS)
    assert sc.correct == 3 and sc.f1 == 1.0


def test_omitido_e_inventado():
    pred = [
        {"descricao": "Pão francês", "quantidade": 2, "valor_total": 3.5},
        {"descricao": "Sacola plástica", "quantidade": 1, "valor_total": 0.1},
    ]
    al = align(GOLD, pred, keys=KEYS, text_key="descricao")
    assert [(i, j) for i, j, _ in al.pairs] == [(0, 0)]
    assert al.omitted == [1, 2]
    assert al.invented == [1]
    sc = item_scores(GOLD, pred, al, fields=FIELDS)
    assert sc.precision == 0.5
    assert sc.recall == pytest.approx(1 / 3)


def test_campo_errado_no_par():
    pred = [dict(GOLD[0], quantidade=3)]
    al = align(GOLD[:1], pred, keys=KEYS, text_key="descricao")
    sc = item_scores(GOLD[:1], pred, al, fields=FIELDS)
    assert sc.per_field["quantidade"] == [0, 1]
    assert sc.correct == 0
    sc = item_scores(GOLD[:1], pred, al, fields=FIELDS, required=["valor_total"])
    assert sc.correct == 1


def test_empate_por_posicao():
    # itens repetidos empatam; o empate vai para o par mais próximo em posição (|i - j|)
    item = {"descricao": "Refrigerante lata", "valor_total": 5.0}
    gold = [item, item]
    pred = [item, item]
    al = align(gold, pred, keys=KEYS, text_key="descricao")
    assert [(i, j) for i, j, _ in al.pairs] == [(0, 0), (1, 1)]
    # um item a mais no início da saída: (1, 1) sai antes de (0, 1); sobra (0, 2)
    pred = [{"descricao": "Bala", "valor_total": 0.5}, item, item]
    al = align(gold, pred, keys=KEYS, text_key="descricao")
    assert [(i, j) for i, j, _ in al.pairs] == [(0, 2), (1, 1)]
    assert al.invented == [0]


def test_deterministico():
    pred = list(reversed(GOLD))
    runs = {tuple(align(GOLD, pred, keys=KEYS, text_key="descricao").pairs) for _ in range(5)}
    assert len(runs) == 1


def test_limiar():
    pred = [{"descricao": "xyz", "valor_total": 99}]
    assert align(GOLD, pred, keys=KEYS, text_key="descricao").pairs == []
    assert align(GOLD, pred, keys=KEYS, text_key="descricao", threshold=0).pairs != []


def test_precisa_de_chave():
    with pytest.raises(ValueError):
        align(GOLD, GOLD)


def test_acumula_documentos():
    total = ItemScores()
    for _ in range(2):
        al = align(GOLD, GOLD[:2], keys=KEYS, text_key="descricao")
        total += item_scores(GOLD, GOLD[:2], al, fields=FIELDS)
    assert (total.n_expected, total.n_predicted, total.correct) == (6, 4, 4)
    assert total.per_field["valor_total"] == [4, 4]
