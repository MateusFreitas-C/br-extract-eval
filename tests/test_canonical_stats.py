import math

import pytest

from br_extract_eval.datasets.canonical import CANONICAL, canonicalize, field_spec, infer_kind
from br_extract_eval.stats import bootstrap_ci, percentile

# Todos os nomes de campo do teste e da validação do br-doc-extraction (conferido no parquet).
DATASET_FIELDS = {
    "cnh": ["categoria_habilitacao", "cpf", "data_1a_habilitacao", "data_emissao",
            "data_nascimento", "data_validade", "doc_identidade", "filiacao_mae", "filiacao_pai",
            "local_emissao", "nome", "nome_completo", "num_registro", "titular"],
    "rg": ["cpf", "data_expedicao", "data_nascimento", "doc_origem", "filiacao_mae",
           "filiacao_pai", "local_nascimento", "naturalidade", "nome_completo", "orgao_emissor",
           "registro_geral", "rg_numero"],
    "invoice": ["address", "company", "data", "date", "empresa", "endereco", "iva_amount",
                "imposto_valor", "invoice_number", "local", "nif_buyer", "nif_seller",
                "nota_fiscal", "total"],
}  # fmt: skip


@pytest.mark.parametrize("doc_type", DATASET_FIELDS)
def test_every_dataset_field_is_mapped(doc_type):
    assert set(DATASET_FIELDS[doc_type]) <= set(CANONICAL[doc_type])


def test_synonyms_share_canonical_name():
    assert {field_spec("cnh", n).name for n in ("nome", "nome_completo", "titular")} == {"nome"}
    assert field_spec("rg", "local_nascimento").name == "naturalidade"
    assert field_spec("invoice", "iva_amount").kind == "moeda"


def test_canonicalize_renames_gold_and_pred():
    props = {"titular": {"type": ["string", "null"]}, "cpf": {"type": ["string", "null"]}}
    cn = canonicalize("cnh", props, {"titular": "A", "cpf": "1"}, {"titular": "B"})
    assert cn.gold == {"nome": "A", "cpf": "1"}
    assert cn.pred == {"nome": "B"}  # campo ausente na saída continua ausente
    assert canonicalize("cnh", props, {}, None).pred is None


def test_canonicalize_rejects_collision():
    props = {"nome": {}, "titular": {}}
    with pytest.raises(ValueError, match="mesmo campo canônico"):
        canonicalize("cnh", props, {}, {})


def test_unknown_field_keeps_name_and_infers_kind():
    assert field_spec("cnh", "renach", {"type": ["string", "null"]}).name == "renach"
    assert infer_kind("x", {"type": ["number", "null"]}) == "moeda"
    assert infer_kind("x", {"description": "Data (formato AAAA-MM-DD)"}) == "data"
    assert infer_kind("x", {"enum": ["A", None]}) == "enum"
    assert infer_kind("cpf_titular", {}) == "cpf"
    assert infer_kind("numero_rg", {}) == "identificador"


def test_percentile_matches_linear_interpolation():
    assert percentile([1, 2, 3, 4], 0.5) == 2.5
    assert percentile([5], 0.95) == 5


def test_bootstrap_is_deterministic_and_bounded():
    per_doc = [(3, 4), (4, 4), (1, 4), (2, 4), (4, 4)]
    a = bootstrap_ci(per_doc, seed=1)
    assert a == bootstrap_ci(per_doc, seed=1)
    assert a[0] <= 14 / 20 <= a[1]


def test_bootstrap_degenerate_and_empty():
    assert bootstrap_ci([(4, 4)] * 5) == (1.0, 1.0)
    assert all(math.isnan(x) for x in bootstrap_ci([]))


def test_bootstrap_stratified_keeps_each_stratum():
    # Um estrato todo certo e outro todo errado: com estratos, a taxa nunca varia.
    per_doc = [(1, 1)] * 3 + [(0, 1)] * 3
    lo, hi = bootstrap_ci(per_doc, strata=["a"] * 3 + ["b"] * 3, n_boot=50)
    assert lo == hi == 0.5
