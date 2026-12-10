"""Adaptador do br-doc-extraction (Hugging Face).

Colunas do parquet: image{bytes,path}, schema (texto "### Esquema JSON: {...}"),
response (JSON do gabarito), type (cnh | rg | invoice).

O schema do dataset usa um formato próprio por campo ({"description", "type", "values"?})
com tipos string | date | number | enum. Aqui ele vira JSON Schema padrão.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from .base import Document

_PREFIX = "### Esquema JSON:"


def parse_dataset_schema(text: str) -> dict[str, Any]:
    body = text.strip()
    if body.startswith(_PREFIX):
        body = body[len(_PREFIX) :]
    # Alguns registros trazem um "### Exemplo de saída" depois do schema: lê só o 1º objeto.
    value, _ = json.JSONDecoder().raw_decode(body.strip())
    return value


def to_json_schema(fields: dict[str, Any]) -> dict[str, Any]:
    props: dict[str, Any] = {}
    for name, spec in fields.items():
        t = spec.get("type", "string")
        desc = spec.get("description", "")
        if t == "date":
            prop = {"type": ["string", "null"], "description": f"{desc} (formato AAAA-MM-DD)"}
        elif t == "number":
            prop = {"type": ["number", "null"], "description": desc}
        elif t == "enum":
            prop = {"type": ["string", "null"], "enum": [*spec.get("values", []), None]}
            prop["description"] = desc
        else:
            prop = {"type": ["string", "null"], "description": desc}
        props[name] = prop
    return {
        "type": "object",
        "properties": props,
        "required": list(props),
        "additionalProperties": False,
    }


def load(parquet: str | Path, limit: int | None = None) -> Iterator[Document]:
    import pyarrow.parquet as pq

    rows = pq.read_table(parquet).to_pylist()
    for i, row in enumerate(rows[:limit] if limit else rows):
        yield Document(
            id=f"{Path(parquet).stem.split('-')[0]}-{i:04d}",
            doc_type=row["type"],
            source=row["image"]["bytes"],
            schema=to_json_schema(parse_dataset_schema(row["schema"])),
            expected=json.loads(row["response"]),
        )
