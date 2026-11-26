from br_extract_eval.datasets.br_doc import parse_dataset_schema, to_json_schema
from br_extract_eval.models.prompt import build_prompt

RAW = (
    '### Esquema JSON: {"cpf": {"description": "CPF", "type": "string"}, '
    '"nasc": {"description": "Nascimento", "type": "date"}, '
    '"total": {"description": "Total", "type": "number"}, '
    '"cat": {"description": "Categoria", "type": "enum", "values": ["A", "B"]}}\n\n '
)


def test_schema_conversion():
    s = to_json_schema(parse_dataset_schema(RAW))
    assert s["required"] == ["cpf", "nasc", "total", "cat"]
    assert s["properties"]["nasc"]["type"] == ["string", "null"]
    assert "AAAA-MM-DD" in s["properties"]["nasc"]["description"]
    assert s["properties"]["total"]["type"] == ["number", "null"]
    assert s["properties"]["cat"]["enum"] == ["A", "B", None]


def test_prompt_contains_schema():
    s = to_json_schema(parse_dataset_schema(RAW))
    assert '"cpf"' in build_prompt(s)


def test_schema_with_trailing_example():
    raw = (
        '### Esquema JSON: {"a": {"type": "string"}}\n\n'
        '### Exemplo de saída:\n```json\n{"a": "x"}\n```'
    )
    assert parse_dataset_schema(raw) == {"a": {"type": "string"}}
