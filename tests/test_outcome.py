import pytest
from fakes import CNPJ, CPF, CPF_MASK, bump_last, make_chave, make_cpf

from br_extract_eval.comparators import KINDS, Kind, Outcome, compare, register_kind


@pytest.mark.parametrize(
    ("gold", "pred", "outcome"),
    [
        (None, None, Outcome.CORRETO),
        ("", "  ", Outcome.CORRETO),
        ("José", None, Outcome.OMITIDO),
        ("José", "", Outcome.OMITIDO),
        ("José", "null", Outcome.OMITIDO),
        (None, "José", Outcome.INVENTADO),
        ("", "José", Outcome.INVENTADO),
        ("José", "João", Outcome.ERRADO),
        ("José da Silva", "JOSE DA SILVA", Outcome.CORRETO),
    ],
)
def test_desfechos(gold, pred, outcome):
    assert compare("texto", gold, pred).outcome is outcome


def test_so_formato():
    r = compare("cpf", CPF_MASK, CPF)
    assert r.ok and r.detail == "so_formato"
    r = compare("cpf", CPF, CPF)
    assert r.ok and r.detail is None


def test_dv_invalido():
    assert compare("cpf", CPF, bump_last(CPF)).detail == "dv_invalido"
    assert compare("cnpj", CNPJ, bump_last(CNPJ)).detail == "dv_invalido"
    ch = make_chave(CNPJ, 1, 10245)
    assert compare("chave_nfe", ch, bump_last(ch)).detail == "dv_invalido"
    # outro CPF válido, mas diferente: erro sem diagnóstico (passaria por qualquer validador)
    outro = make_cpf("987654321")
    r = compare("cpf", CPF, outro)
    assert r.outcome is Outcome.ERRADO and r.detail is None


def test_cpf_cnpj():
    assert compare("cpf_cnpj", CPF_MASK, CPF).ok
    assert compare("cpf_cnpj", CNPJ, f"CNPJ: {CNPJ}").ok
    assert compare("cpf_cnpj", CNPJ, bump_last(CNPJ)).detail == "dv_invalido"


def test_data_e_numeros():
    assert compare("data", "2024-11-02", "02/11/2024").ok
    assert compare("data", "2024-11-02", "2024-02-11").detail == "dia_mes_trocados"
    assert compare("data", "2024-11-02", "ontem").detail == "tipo_invalido"
    assert compare("moeda", 35.0, "R$ 35,00").ok
    assert compare("moeda", 35.0, "trinta").detail == "tipo_invalido"
    assert compare("quantidade", 1, "1.000").ok
    assert compare("inteiro", "000123", 123).ok
    assert compare("identificador", "A/31036", "a 31036").ok
    assert not compare("identificador", "FTR 2/68637", "268637").ok
    assert compare("enum", "AB", "ab").ok


def test_texto_fuzzy():
    assert not compare("texto", "MARIA NOGUEIRA", "MARIA NOQUEIRA").ok
    assert compare("texto", "MARIA NOGUEIRA", "MARIA NOQUEIRA", threshold=0.85).ok


def test_tipo_desconhecido():
    with pytest.raises(ValueError, match="desconhecido"):
        compare("placa", "ABC1D23", "ABC1D23")


def test_register_kind():
    register_kind("cep_teste", Kind(lambda g, p: g.replace("-", "") == p.replace("-", "")))
    try:
        assert compare("cep_teste", "70040-010", "70040010").ok
        with pytest.raises(ValueError, match="já registrado"):
            register_kind("cep_teste", Kind(lambda g, p: True))
    finally:
        KINDS.pop("cep_teste")
