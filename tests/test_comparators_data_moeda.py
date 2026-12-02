from datetime import date
from decimal import Decimal

import pytest

from br_extract_eval.comparators import data, moeda


@pytest.mark.parametrize(
    "value",
    [
        "2008-11-17",
        "2008-11-17T00:00:00",
        "17/11/2008",
        "17-11-2008",
        "17.11.2008",
        "17/11/08",
        "2008/11/17",
        "17112008",
        "17 de novembro de 2008",
        "17 NOV 2008",
        "17/nov/2008",
        " 17 de Novembro de 2008 ",
        date(2008, 11, 17),
    ],
)
def test_data_formatos(value):
    assert data.parse(value) == date(2008, 11, 17)
    assert data.equals("2008-11-17", value)
    assert data.normalize(value) == "2008-11-17"


@pytest.mark.parametrize("value", ["31/02/2024", "", None, "amanhã", "2024-13-01", 20081117])
def test_data_invalida(value):
    assert data.parse(value) is None
    assert not data.equals(value, value)


def test_data_ano_dois_digitos():
    assert data.parse("01/01/49") == date(2049, 1, 1)
    assert data.parse("01/01/50") == date(1950, 1, 1)


def test_data_oito_digitos_aaaammdd():
    # ddmmaaaa daria ano 1216; fora de 1900–2099, vale a leitura aaaammdd
    assert data.parse("20011216") == date(2001, 12, 16)


def test_dia_mes_trocados():
    assert data.swapped_day_month("2024-11-02", "2024-02-11")
    assert data.swapped_day_month("02/11/2024", "11/02/2024")
    assert not data.swapped_day_month("2024-11-02", "2024-11-02")
    assert not data.swapped_day_month("2024-11-02", "2024-11-03")
    assert not data.swapped_day_month("2024-11-02", "2023-02-11")


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("R$ 1.234,56", "1234.56"),
        ("1234,56", "1234.56"),
        ("1234.56", "1234.56"),
        ("1,234.56", "1234.56"),
        ("1.234.567,8", "1234567.8"),
        ("1.234", "1234"),
        ("35,00", "35.00"),
        ("-12,50", "-12.50"),
        ("R$ 10", "10"),
        (35, "35"),
        (35.5, "35.5"),
    ],
)
def test_moeda_parse(value, expected):
    assert moeda.parse(value) == Decimal(expected)


@pytest.mark.parametrize("value", [None, "", "abc", "R$", True, "1,2,3x"])
def test_moeda_parse_invalido(value):
    assert moeda.parse(value) is None


def test_moeda_equals_tolerancia():
    assert moeda.equals("R$ 35,00", 35)
    assert moeda.equals("35,00", "35,01")
    assert not moeda.equals("35,00", "35,02")
    assert moeda.equals("35,00", "35,05", tol=0.1)
    assert not moeda.equals(None, None)
    assert moeda.normalize("R$ 1.234,5") == "1234.50"


@pytest.mark.parametrize("value", ["1.000", "1,0000", "1", 1, 1.0, "1,000"])
def test_quantidade_um(value):
    assert moeda.parse_quantidade(value) == 1
    assert moeda.equals_quantidade(1, value)


def test_quantidade_vs_moeda_no_ponto_ambiguo():
    assert moeda.parse("1.000") == 1000
    assert moeda.parse_quantidade("1.000") == 1
    assert moeda.parse_quantidade("2.500") == Decimal("2.5")
    assert not moeda.equals_quantidade("1.000", "1.001", tol=0)
