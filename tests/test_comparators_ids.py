import pytest
from fakes import CNPJ, CPF, make_chave

from br_extract_eval.comparators import chave_nfe, cnpj, cpf


def test_cpf():
    masked = f"{CPF[:3]}.{CPF[3:6]}.{CPF[6:9]}-{CPF[9:]}"
    assert cpf.is_valid(masked)
    assert cpf.equals(masked, CPF)
    wrong = CPF[:-1] + str((int(CPF[-1]) + 1) % 10)
    assert not cpf.is_valid(wrong)
    assert not cpf.equals(CPF, wrong)
    assert not cpf.is_valid("111.111.111-11")


def test_cnpj():
    masked = f"{CNPJ[:2]}.{CNPJ[2:5]}.{CNPJ[5:8]}/{CNPJ[8:12]}-{CNPJ[12:]}"
    assert cnpj.is_valid(masked)
    assert cnpj.equals(masked, CNPJ)
    assert not cnpj.is_valid(CNPJ[:-1] + str((int(CNPJ[-1]) + 1) % 10))
    assert not cnpj.is_valid("00000000000000")


def test_chave_nfe():
    ch = make_chave(CNPJ, 1, 10245)
    spaced = " ".join(ch[i : i + 4] for i in range(0, 44, 4))
    assert chave_nfe.is_valid(spaced)
    info = chave_nfe.parse(spaced)
    assert (info.cnpj, info.serie, info.numero, info.modelo) == (CNPJ, 1, 10245, "55")
    assert not chave_nfe.is_valid(ch[:-1] + str((int(ch[-1]) + 1) % 10))
    assert chave_nfe.parse("123") is None


@pytest.mark.parametrize("mod", [cpf, cnpj, chave_nfe])
def test_equals_rejects_empty(mod):
    assert not mod.equals("", "")


def test_nif_portugues():
    from br_extract_eval.comparators import compare, nif

    assert nif.is_valid("508799589") and nif.is_valid("PT508799589")
    assert not nif.is_valid("508799588") and not nif.is_valid("50879958")
    assert compare("nif", "502607300", "NIF502607300").detail == "so_formato"
    assert compare("nif", "500077568", "500077569").detail == "dv_invalido"
