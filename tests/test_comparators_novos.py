"""texto por palavras, enum com sinônimos, conjunto e tipos registrados depois."""

import pytest

from br_extract_eval.comparators import (
    KINDS,
    Kind,
    Outcome,
    compare,
    conjunto_items,
    register_kind,
    token_similarity,
)


def test_texto_tokens_ignores_order_and_accents():
    r = compare("texto", "Posto Boa Viagem Ltda", "LTDA POSTO BOA VIAGEM", similaridade="tokens")
    assert r.ok and r.detail == "so_formato"
    assert not compare(
        "texto", "Posto Boa Viagem Ltda", "Posto Boa Viagem", similaridade="tokens"
    ).ok
    assert compare(
        "texto", "Posto Boa Viagem Ltda", "Posto Boa Viagem", similaridade="tokens", threshold=0.8
    ).ok
    assert token_similarity("a b c d", "a b") == pytest.approx(2 * 2 / 6)


def test_texto_default_unchanged_and_bad_mode():
    assert not compare("texto", "Posto Boa Viagem", "Viagem Boa Posto").ok
    with pytest.raises(ValueError, match="similaridade"):
        compare("texto", "a", "b", similaridade="semantica")


def test_enum_without_synonyms_keeps_casefold_only():
    assert compare("enum", "AB", "ab").ok
    assert not compare("enum", "Cível", "Civel").ok


def test_enum_with_synonyms():
    syn = {"NFC-e": ["cupom fiscal", "nota fiscal de consumidor"]}
    assert compare("enum", "NFC-e", "Cupom Fiscal", sinonimos=syn).ok
    assert not compare("enum", "nfce", "NFC e", sinonimos={}).ok  # "nfce" != "nfc e"
    assert compare("enum", "Cível", "civel", sinonimos={}).ok
    assert not compare("enum", "NFC-e", "NF-e", sinonimos=syn).ok


def test_conjunto():
    assert conjunto_items("Dinheiro; PIX, ") == {"dinheiro", "pix"}
    assert conjunto_items(["PIX", "Dinheiro"]) == {"dinheiro", "pix"}
    assert compare("conjunto", "dinheiro, pix", "PIX; Dinheiro").ok
    partial = compare("conjunto", "dinheiro, pix", "pix")
    assert partial.outcome is Outcome.ERRADO and partial.detail == "parcial"
    none = compare("conjunto", "dinheiro, pix", "cheque")
    assert none.outcome is Outcome.ERRADO and none.detail is None
    syn = {"cartao": ["cartão de débito", "cartão de crédito"]}
    assert compare("conjunto", "cartao, pix", "Cartão de crédito; PIX", sinonimos=syn).ok
    assert compare("conjunto", "a e b", "b e a", sep=[" e "]).ok


def test_register_kind_reaches_extractbench():
    pytest.importorskip("extract_bench")
    from br_extract_eval.extractbench import evaluate, schema_from_kinds

    name = "teste_par"
    register_kind(name, Kind(lambda g, p: int(g) % 2 == int(p) % 2), override=True)
    try:
        ev = evaluate(schema_from_kinds({"x": name}), {"x": "2"}, {"x": "4"})
        assert ev.fields["x"].ok
    finally:
        KINDS.pop(name, None)
