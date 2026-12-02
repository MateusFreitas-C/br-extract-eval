import pytest

pytest.importorskip("extract_bench")

from extract_bench.evaluation import global_metric_registry  # noqa: E402
from fakes import CPF, CPF_MASK  # noqa: E402

from br_extract_eval.comparators import KINDS, Outcome  # noqa: E402
from br_extract_eval.extractbench import (  # noqa: E402
    evaluate,
    field_schema,
    list_schema,
    schema_from_kinds,
)

SCHEMA = schema_from_kinds(
    {
        "cpf": "cpf",
        "nome": "texto",
        "nascimento": "data",
        "expedicao": "data",
        "uf": "enum",
        "total": "moeda",
        "itens": list_schema(
            {"descricao": "texto", "quantidade": "quantidade", "valor_total": "moeda"},
            keys={"valor_total": "moeda"},
            text_key="descricao",
            required=["quantidade", "valor_total"],
        ),
    }
)
GOLD = {
    "cpf": CPF_MASK,
    "nome": "José da Silva",
    "nascimento": "2008-11-17",
    "expedicao": "2020-01-05",
    "uf": "DF",
    "total": "35,00",  # texto num campo number: abortava o documento no ExtractBench puro
    "itens": [
        {"descricao": "Pão francês", "quantidade": 2, "valor_total": 3.5},
        {"descricao": "Leite", "quantidade": 1, "valor_total": 5.0},
    ],
}


def test_metricas_registradas():
    for kind in KINDS:
        assert global_metric_registry.has_metric(f"br_{kind}")
    assert global_metric_registry.has_metric("br_lista")


def test_sonda_so_formato_passa_tudo():
    pred = {
        "cpf": CPF,
        "nome": "JOSE DA SILVA",
        "nascimento": "17/11/2008",
        "expedicao": "05/01/2020",
        "uf": "df",
        "total": 35,
        "itens": [
            {"descricao": "LEITE", "quantidade": "1.000", "valor_total": "5,00"},
            {"descricao": "PAO FRANCES", "quantidade": "2,0000", "valor_total": "R$ 3,50"},
        ],
    }
    r = evaluate(SCHEMA, GOLD, pred)
    assert set(r.fields) == {"cpf", "nome", "nascimento", "expedicao", "uf", "total"}
    assert all(f.ok for f in r.fields.values()), r.fields
    assert r.fields["cpf"].detail == "so_formato"
    assert r.lists["itens"]["f1"] == 1.0 and r.lists["itens"]["passed"]


def test_tipo_errado_nao_aborta_o_documento():
    pred = dict(GOLD, nome=None, total="trinta e cinco", itens="nenhum")
    r = evaluate(SCHEMA, GOLD, pred)
    assert r.fields["nome"].outcome is Outcome.OMITIDO
    assert r.fields["total"].outcome is Outcome.ERRADO
    assert r.fields["total"].detail == "tipo_invalido"
    assert r.fields["cpf"].ok
    assert r.lists["itens"]["recall"] == 0.0
    assert {i.path for i in r.issues} == {"total", "itens"}


def test_saida_nula_conta_como_omissao():
    r = evaluate(SCHEMA, GOLD, None)
    assert {f.outcome for f in r.fields.values()} == {Outcome.OMITIDO}


def test_campo_trocado():
    pred = dict(GOLD, nascimento="05/01/2020", expedicao="17/11/2008")
    r = evaluate(SCHEMA, GOLD, pred)
    assert r.fields["nascimento"].detail == "campo_trocado"
    assert r.fields["expedicao"].detail == "campo_trocado"


def test_inventado_e_params():
    schema = schema_from_kinds({"apelido": "texto", "nome": field_schema("texto", threshold=0.8)})
    gold = {"apelido": None, "nome": "Maria Nogueira"}
    r = evaluate(schema, gold, {"apelido": "Zé", "nome": "Maria Noqueira"})
    assert r.fields["apelido"].outcome is Outcome.INVENTADO
    assert r.fields["nome"].ok


def test_metrica_padrao_do_extractbench_convive():
    codigo = {"type": "string", "evaluation_config": "string_exact"}
    schema = {"type": "object", "properties": {"codigo": codigo}}
    r = evaluate(schema, {"codigo": "A1"}, {"codigo": None})
    assert r.fields["codigo"].outcome is Outcome.OMITIDO
    assert evaluate(schema, {"codigo": "A1"}, {"codigo": "A1"}).fields["codigo"].ok


def test_lista_de_valores_simples():
    schema = {
        "type": "object",
        "properties": {
            "telefones": {
                "type": "array",
                "items": {"type": "string"},
                "evaluation_config": {
                    "metrics": [{"metric_id": "br_lista", "params": {"item_kind": "inteiro"}}]
                },
            }
        },
    }
    gold = {"telefones": ["(61) 3333-4444", "61 99999-0000"]}
    r = evaluate(schema, gold, {"telefones": ["61999990000"]})
    t = r.lists["telefones"]
    assert (t["precision"], t["recall"]) == (1.0, 0.5)
    assert t["omitted"] == [0] and not t["passed"]
