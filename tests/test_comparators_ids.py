import pytest

from br_extract_eval.comparators import chave_nfe, cnpj, cpf


def _make_cpf(base9: str) -> str:
    d = base9
    for n in (9, 10):
        s = sum(int(d[i]) * (n + 1 - i) for i in range(n))
        d += str((s * 10 % 11) % 10)
    return d


def _make_cnpj(base12: str) -> str:
    d = base12 + str(cnpj._dv(base12, cnpj._W1))
    return d + str(cnpj._dv(d, cnpj._W2))


CPF = _make_cpf("123456789")
CNPJ = _make_cnpj("112223330001")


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


def _make_chave(cnpj_: str, serie: int, numero: int) -> str:
    base = f"532411{cnpj_}55{serie:03d}{numero:09d}112345678"
    return base + str(chave_nfe.dv(base))


def test_chave_nfe():
    ch = _make_chave(CNPJ, 1, 10245)
    spaced = " ".join(ch[i : i + 4] for i in range(0, 44, 4))
    assert chave_nfe.is_valid(spaced)
    info = chave_nfe.parse(spaced)
    assert (info.cnpj, info.serie, info.numero, info.modelo) == (CNPJ, 1, 10245, "55")
    assert not chave_nfe.is_valid(ch[:-1] + str((int(ch[-1]) + 1) % 10))
    assert chave_nfe.parse("123") is None


@pytest.mark.parametrize("mod", [cpf, cnpj, chave_nfe])
def test_equals_rejects_empty(mod):
    assert not mod.equals("", "")
