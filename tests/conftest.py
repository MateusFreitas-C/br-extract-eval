"""Dataset br-doc sintético em parquet, para testar runner e relatório sem baixar nada."""

import json

import pytest

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 16

CNH_SCHEMA = (
    '### Esquema JSON: {"nome_completo": {"description": "Nome", "type": "string"}, '
    '"cpf": {"description": "CPF", "type": "string"}, '
    '"data_nascimento": {"description": "Nascimento", "type": "date"}, '
    '"categoria_habilitacao": {"description": "Categoria", "type": "enum", '
    '"values": ["A", "B", "AB"]}}'
)
RG_SCHEMA = (
    '### Esquema JSON: {"nome_completo": {"description": "Nome", "type": "string"}, '
    '"rg_numero": {"description": "RG", "type": "string"}, '
    '"data_expedicao": {"description": "Expedição", "type": "date"}}'
)
INVOICE_SCHEMA = (
    '### Esquema JSON: {"empresa": {"description": "Empresa", "type": "string"}, '
    '"total": {"description": "Total", "type": "number"}}'
)

ROWS = [
    ("cnh", CNH_SCHEMA, {"nome_completo": "Maria Nogueira", "cpf": "529.982.247-25",
                         "data_nascimento": "1990-11-02", "categoria_habilitacao": "AB"}),
    ("rg", RG_SCHEMA, {"nome_completo": "José da Silva", "rg_numero": "12.345.678-9",
                       "data_expedicao": "2010-01-05"}),
    ("invoice", INVOICE_SCHEMA, {"empresa": "Padaria Lisboa", "total": "35,00"}),
    ("cnh", CNH_SCHEMA, {"nome_completo": "Ana Souza", "cpf": "111.444.777-35",
                         "data_nascimento": "1985-03-04", "categoria_habilitacao": "B"}),
]  # fmt: skip


@pytest.fixture
def br_doc_dir(tmp_path):
    pa = pytest.importorskip("pyarrow")
    pq = pytest.importorskip("pyarrow.parquet")
    rows = [
        {
            "image": {"bytes": PNG, "path": f"{i}.png"},
            "schema": schema,
            "response": json.dumps(gold, ensure_ascii=False),
            "type": t,
        }
        for i, (t, schema, gold) in enumerate(ROWS)
    ]
    base = tmp_path / "br-doc"
    (base / "data").mkdir(parents=True)
    pq.write_table(pa.Table.from_pylist(rows), base / "data" / "test-00000-of-00001.parquet")
    return base
