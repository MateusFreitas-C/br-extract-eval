import json

import pytest

pytest.importorskip("extract_bench")

from test_runner import FakeModel  # noqa: E402

from br_extract_eval.datasets import load_dataset, resolve_dataset  # noqa: E402
from br_extract_eval.datasets.corrections import (  # noqa: E402
    Correction,
    CorrectionMismatchError,
    save_corrections,
)
from br_extract_eval.report import build_report, to_markdown, write_report  # noqa: E402

OUTPUTS = [
    # CNH: tudo certo, data em dd/mm/aaaa e CPF sem máscara (só formato)
    {"nome_completo": "MARIA NOGUEIRA", "cpf": "52998224725",
     "data_nascimento": "02/11/1990", "categoria_habilitacao": "AB"},
    # RG: um dígito errado no RG (leitura) e data em branco (estrutura)
    {"nome_completo": "Jose da Silva", "rg_numero": "12.345.678-0", "data_expedicao": None},
    # fatura: o modelo não devolveu JSON
    RuntimeError("Resposta não é um objeto JSON"),
    # CNH: nascimento com dia e mês trocados (leitura)
    {"nome_completo": "Ana Souza", "cpf": "111.444.777-35",
     "data_nascimento": "1985-04-03", "categoria_habilitacao": "B"},
]  # fmt: skip


@pytest.fixture
def run_dir(br_doc_dir, tmp_path):
    from br_extract_eval.runner import run

    docs = load_dataset("br-doc", "test", data_dir=br_doc_dir)
    model = FakeModel(OUTPUTS, price={"input": 0.5, "output": 2.0})
    spec = resolve_dataset("br-doc", "test", br_doc_dir)
    return run(model, docs, tmp_path / "run", dataset=spec, retries=0)


def test_report_by_type_and_error_class(run_dir, br_doc_dir):
    rep = build_report(run_dir, data_dir=br_doc_dir, n_boot=200)

    cnh = rep["by_type"]["cnh"]
    assert cnh["n_docs"] == 2 and cnh["n_fields"] == 8 and cnh["correct"] == 7
    assert cnh["correct_format_only"] == 3  # caixa do nome, cpf sem máscara, data dd/mm/aaaa
    assert cnh["errors"] == {"leitura": 1, "estrutura": 0}
    assert cnh["fields"]["data_nascimento"]["details"] == {
        "correto:so_formato": 1,
        "errado:dia_mes_trocados": 1,
    }
    # nomes canônicos: nome_completo -> nome, rg_numero -> registro_geral, empresa -> emissor
    assert "nome" in cnh["fields"]
    rg = rep["by_type"]["rg"]
    assert set(rg["fields"]) == {"nome", "registro_geral", "data_expedicao"}
    assert rg["errors"] == {"leitura": 1, "estrutura": 1}
    inv = rep["by_type"]["invoice"]
    assert set(inv["fields"]) == {"emissor", "total"}
    assert inv["fields"]["total"]["details"] == {"omitido:sem_resposta": 1}

    total = rep["overall"]
    assert total["n_fields"] == 13 and total["correct"] == 8
    assert total["errors"] == {"leitura": 2, "estrutura": 3}
    lo, hi = total["ci95"]
    assert 0 <= lo <= total["accuracy"] <= hi <= 1


def test_report_cost_and_latency(run_dir, br_doc_dir):
    cost = build_report(run_dir, data_dir=br_doc_dir, n_boot=50)["cost"]
    assert cost["n_calls"] == 4 and cost["n_errors"] == 1
    assert cost["latency_s"]["max"] == pytest.approx(2.0)
    assert cost["tokens_mean"] == {"input": 800, "output": 100}
    # 800 * 0.5 + 100 * 2.0 = 600 por milhão -> US$ 0,0006 por documento
    assert cost["cost_usd"]["per_doc_mean"] == pytest.approx(0.0006)
    assert cost["cost_usd"]["price_date"] == "2026-12-03"


def test_report_without_price_says_nd(br_doc_dir, tmp_path):
    from br_extract_eval.runner import run

    docs = load_dataset("br-doc", "test", data_dir=br_doc_dir, limit=1)
    spec = resolve_dataset("br-doc", "test", br_doc_dir)
    out = run(FakeModel([{}]), docs, tmp_path / "r", dataset=spec)
    rep = build_report(out, data_dir=br_doc_dir, n_boot=10)
    assert rep["cost"]["cost_usd"] is None
    assert "Custo: n/d" in to_markdown(rep)
    assert rep["meta"]["n_docs"] == 1  # só o que o run cobriu


def test_report_applies_corrections(run_dir, br_doc_dir, tmp_path):
    corr = tmp_path / "br-doc.json"
    save_corrections(corr, [Correction("test-0001", "rg_numero", "12.345.678-9", "12.345.678-0")])
    rep = build_report(run_dir, data_dir=br_doc_dir, corrections=corr, n_boot=10)
    meta = rep["meta"]
    assert meta["corrections"]["file"] == "br-doc.json"
    assert meta["corrections"]["applied"] == 1
    assert len(meta["corrections"]["sha256"]) == 64
    assert len(meta["prompt_sha256"]) == 64
    assert rep["by_type"]["rg"]["fields"]["registro_geral"]["correct"] == 1

    save_corrections(corr, [Correction("test-0001", "rg_numero", "outro", "x")])
    with pytest.raises(CorrectionMismatchError):
        build_report(run_dir, data_dir=br_doc_dir, corrections=corr, n_boot=10)


def test_report_files_have_no_document_values(run_dir, br_doc_dir):
    rep = build_report(run_dir, data_dir=br_doc_dir, n_boot=10)
    js, md = write_report(rep, run_dir)
    text = js.read_text() + md.read_text()
    for value in ("Nogueira", "NOGUEIRA", "529.982", "12.345.678", "Padaria"):
        assert value not in text
    assert json.loads(js.read_text())["docs"][0]["fields"]["categoria_habilitacao"] == "correto"
    assert "| **Total** |" in md.read_text()


def test_report_detects_other_dataset_file(run_dir, br_doc_dir):
    manifest = json.loads((run_dir / "run.json").read_text())
    manifest["dataset"]["sha256"] = "0" * 64
    (run_dir / "run.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="sha256"):
        build_report(run_dir, data_dir=br_doc_dir, n_boot=10)
