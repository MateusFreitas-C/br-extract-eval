"""Documentos fictícios com dígitos verificadores válidos, para os testes."""

from br_extract_eval.comparators import chave_nfe, cnpj


def make_cpf(base9: str) -> str:
    d = base9
    for n in (9, 10):
        s = sum(int(d[i]) * (n + 1 - i) for i in range(n))
        d += str((s * 10 % 11) % 10)
    return d


def make_cnpj(base12: str) -> str:
    d = base12 + str(cnpj._dv(base12, cnpj._W1))
    return d + str(cnpj._dv(d, cnpj._W2))


def make_chave(cnpj_: str, serie: int, numero: int) -> str:
    base = f"532411{cnpj_}55{serie:03d}{numero:09d}112345678"
    return base + str(chave_nfe.dv(base))


def bump_last(d: str) -> str:
    """Troca o último dígito: o mesmo documento com o DV errado."""
    return d[:-1] + str((int(d[-1]) + 1) % 10)


CPF = make_cpf("123456789")
CPF_MASK = f"{CPF[:3]}.{CPF[3:6]}.{CPF[6:9]}-{CPF[9:]}"
CNPJ = make_cnpj("112223330001")
