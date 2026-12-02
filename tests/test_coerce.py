from br_extract_eval.coerce import coerce_document, prepare_schema

SCHEMA = {
    "type": "object",
    "properties": {
        "nome": {"type": "string"},
        "apelido": {"type": ["string", "null"]},
        "total": {"type": "number"},
        "parcelas": {"type": "integer"},
        "pago": {"type": "boolean"},
        "itens": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "quantidade": {
                        "type": "number",
                        "evaluation_config": {"metrics": [{"metric_id": "br_quantidade"}]},
                    },
                    "valor": {"type": "number"},
                },
            },
        },
    },
}


def test_prepare_schema():
    s = prepare_schema(SCHEMA)
    assert "nullable" not in s
    assert s["properties"]["nome"]["nullable"] is True
    assert s["properties"]["apelido"] == {"type": "string", "nullable": True}
    assert s["properties"]["itens"]["items"]["properties"]["valor"]["nullable"] is True
    assert SCHEMA["properties"]["apelido"]["type"] == ["string", "null"]  # original intacto


def test_coerce_converte_tipos():
    gold = {"nome": "Ana", "total": "35,00", "parcelas": "3", "pago": "sim"}
    pred = {
        "nome": 123,
        "total": "R$ 35",
        "parcelas": 3.0,
        "pago": True,
        "itens": [{"quantidade": "1.000", "valor": "1.234,50"}],
        "extra": "fica",
    }
    g, p, issues = coerce_document(SCHEMA, gold, pred)
    assert issues == []
    assert g == {"nome": "Ana", "total": 35.0, "parcelas": 3, "pago": True}
    assert p["nome"] == "123" and p["total"] == 35.0 and p["parcelas"] == 3
    assert p["itens"] == [{"quantidade": 1.0, "valor": 1234.5}]
    assert p["extra"] == "fica"


def test_coerce_registra_falhas_por_campo():
    pred = {"total": "abc", "parcelas": 2.5, "nome": {"x": 1}, "itens": "nenhum", "pago": "talvez"}
    _, p, issues = coerce_document(SCHEMA, {}, pred)
    assert p == {"total": None, "parcelas": None, "nome": None, "itens": None, "pago": None}
    assert {(i.path, i.side, i.expected) for i in issues} == {
        ("total", "pred", "number"),
        ("parcelas", "pred", "integer"),
        ("nome", "pred", "string"),
        ("itens", "pred", "array"),
        ("pago", "pred", "boolean"),
    }


def test_coerce_caminho_dentro_de_lista():
    _, _, issues = coerce_document(SCHEMA, {}, {"itens": [{"valor": 1}, {"valor": "x"}]})
    assert [i.path for i in issues] == ["itens[1].valor"]


def test_saida_que_nao_e_objeto():
    _, p, issues = coerce_document(SCHEMA, {"nome": "Ana"}, ["lista"])
    assert p == {}
    assert issues[0].expected == "object"
    _, p, issues = coerce_document(SCHEMA, {"nome": "Ana"}, None)
    assert p == {} and issues == []


def test_nulos_passam_intactos():
    g, p, issues = coerce_document(SCHEMA, {"total": None}, {"total": None, "nome": None})
    assert g == {"total": None} and p == {"total": None, "nome": None} and issues == []
