"""Campos canônicos: o mesmo campo, com o mesmo nome, em todos os schemas de um tipo.

O br-doc-extraction tem 4 a 5 schemas por tipo de documento, e o mesmo campo aparece com nomes
diferentes (`nome`, `nome_completo` e `titular`; `company` e `empresa`). O ranking por campo
precisa de um nome só. O modelo continua recebendo o schema original do documento: o nome
canônico só existe na avaliação.

Cada entrada diz o nome canônico e o tipo brasileiro do campo (ver `comparators.KINDS`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class FieldSpec:
    name: str
    kind: str
    params: dict[str, Any] = field(default_factory=dict)


def _f(name: str, kind: str, **params: Any) -> FieldSpec:
    return FieldSpec(name, kind, params)


# Endereço de fatura portuguesa: o gabarito vem em minúsculas e abreviado de jeitos diferentes
# ("av." e "avenida"), então o texto usa similaridade, não igualdade.
_ENDERECO = _f("endereco", "texto", threshold=0.85)

CANONICAL: dict[str, dict[str, FieldSpec]] = {
    "cnh": {
        "nome": _f("nome", "texto"),
        "nome_completo": _f("nome", "texto"),
        "titular": _f("nome", "texto"),
        "cpf": _f("cpf", "cpf"),
        "doc_identidade": _f("doc_identidade", "identificador"),
        "num_registro": _f("num_registro", "identificador"),
        "data_nascimento": _f("data_nascimento", "data"),
        "data_emissao": _f("data_emissao", "data"),
        "data_validade": _f("data_validade", "data"),
        "data_1a_habilitacao": _f("data_1a_habilitacao", "data"),
        "categoria_habilitacao": _f("categoria_habilitacao", "enum"),
        "filiacao_mae": _f("filiacao_mae", "texto"),
        "filiacao_pai": _f("filiacao_pai", "texto"),
        "local_emissao": _f("local_emissao", "texto"),
    },
    "rg": {
        "nome_completo": _f("nome", "texto"),
        "cpf": _f("cpf", "cpf"),
        "registro_geral": _f("registro_geral", "identificador"),
        "rg_numero": _f("registro_geral", "identificador"),
        "data_expedicao": _f("data_expedicao", "data"),
        "data_nascimento": _f("data_nascimento", "data"),
        "naturalidade": _f("naturalidade", "texto"),
        "local_nascimento": _f("naturalidade", "texto"),
        "orgao_emissor": _f("orgao_emissor", "texto"),
        "doc_origem": _f("doc_origem", "texto"),
        "filiacao_mae": _f("filiacao_mae", "texto"),
        "filiacao_pai": _f("filiacao_pai", "texto"),
    },
    "invoice": {
        "company": _f("emissor", "texto"),
        "empresa": _f("emissor", "texto"),
        "date": _f("data_emissao", "data"),
        "data": _f("data_emissao", "data"),
        "invoice_number": _f("numero", "identificador"),
        "nota_fiscal": _f("numero", "identificador"),
        "total": _f("total", "moeda"),
        "iva_amount": _f("imposto", "moeda"),
        "imposto_valor": _f("imposto", "moeda"),
        "nif_buyer": _f("nif_comprador", "nif"),
        "nif_seller": _f("nif_emitente", "nif"),
        "address": _ENDERECO,
        "endereco": _ENDERECO,
        "local": _ENDERECO,
    },
}

_ID_FIELDS = re.compile(r"cpf|doc_identidade|registro|numero|number|nif|rg")


def infer_kind(name: str, spec: dict[str, Any]) -> str:
    """Tipo brasileiro de um campo fora da tabela, pelo tipo do schema e pelo nome."""
    types = spec.get("type", "string")
    types = [types] if isinstance(types, str) else list(types)
    if "number" in types or "integer" in types:
        return "moeda"
    is_date = spec.get("format") == "date" or "date" in types
    if is_date or "AAAA-MM-DD" in spec.get("description", ""):
        return "data"
    if "enum" in spec:
        return "enum"
    if "cpf" in name:
        return "cpf"
    if "cnpj" in name:
        return "cnpj"
    if _ID_FIELDS.search(name):
        return "identificador"
    return "texto"


def field_spec(doc_type: str, name: str, schema_spec: dict[str, Any] | None = None) -> FieldSpec:
    """Nome canônico e tipo de um campo; fora da tabela, mantém o nome e infere o tipo."""
    if (spec := CANONICAL.get(doc_type, {}).get(name)) is not None:
        return spec
    return FieldSpec(name, infer_kind(name, schema_spec or {}))


@dataclass(frozen=True)
class Canonical:
    specs: dict[str, FieldSpec]  # nome canônico -> spec
    gold: dict[str, Any]
    pred: dict[str, Any] | None
    renamed: dict[str, str]  # nome no dataset -> nome canônico


def canonicalize(
    doc_type: str,
    properties: dict[str, dict[str, Any]],
    gold: dict[str, Any],
    pred: dict[str, Any] | None,
) -> Canonical:
    """Renomeia gabarito e saída para os campos canônicos do tipo.

    Só entram os campos do schema do documento. Se dois campos do mesmo schema caírem no mesmo
    nome canônico, é erro: a tabela estaria juntando campos que o dataset separa.
    """
    specs: dict[str, FieldSpec] = {}
    renamed: dict[str, str] = {}
    for name, schema_spec in properties.items():
        spec = field_spec(doc_type, name, schema_spec)
        if spec.name in specs:
            raise ValueError(
                f"{doc_type}: {name!r} e {[k for k, v in renamed.items() if v == spec.name]} "
                f"caem no mesmo campo canônico {spec.name!r}."
            )
        specs[spec.name] = spec
        renamed[name] = spec.name
    new_gold = {renamed[k]: gold.get(k) for k in properties}
    new_pred = None
    if isinstance(pred, dict):
        new_pred = {renamed[k]: pred.get(k) for k in properties if k in pred}
    return Canonical(specs=specs, gold=new_gold, pred=new_pred, renamed=renamed)


def from_fields(
    fields: dict[str, FieldSpec],
    gold: dict[str, Any],
    pred: dict[str, Any] | None,
    ignored: frozenset[str] = frozenset(),
) -> Canonical:
    """Mesmo papel de ``canonicalize`` para conjuntos que declaram os campos (dataset.toml): os
    nomes já são os canônicos. Campos em ``ignored`` saem da avaliação deste documento.

    Um ``conjunto`` que o modelo devolveu como lista JSON vira texto separado por vírgula. Com o
    parâmetro ``zero_e_vazio``, 0 vale como campo vazio dos dois lados (ex.: desconto).
    """
    specs: dict[str, FieldSpec] = {}
    zero_empty: set[str] = set()
    for n, s in fields.items():
        if n in ignored:
            continue
        if s.params.get("zero_e_vazio"):
            zero_empty.add(n)
            s = FieldSpec(
                s.name, s.kind, {k: v for k, v in s.params.items() if k != "zero_e_vazio"}
            )
        specs[n] = s

    def clean(n: str, v: Any) -> Any:
        if n in zero_empty and _is_zero(v):
            return None
        if specs[n].kind == "conjunto" and isinstance(v, list):
            return ", ".join(str(x) for x in v if x is not None)
        return v

    new_pred = None
    if isinstance(pred, dict):
        new_pred = {n: clean(n, pred[n]) for n in specs if n in pred}
    return Canonical(
        specs=specs,
        gold={n: clean(n, gold.get(n)) for n in specs},
        pred=new_pred,
        renamed={n: n for n in specs},
    )


def _is_zero(v: Any) -> bool:
    if isinstance(v, bool) or v is None:
        return False
    if isinstance(v, int | float):
        return v == 0
    return isinstance(v, str) and v.strip() in ("0", "0,00", "0.00", "0,0", "0.0")
