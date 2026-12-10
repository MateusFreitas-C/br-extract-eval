"""Carregador genérico com o exemplo de examples/minimo, copiado para uma pasta temporária."""

import json
import shutil
from pathlib import Path

import pytest

from br_extract_eval.cli import main
from br_extract_eval.datasets import load_dataset, resolve_dataset
from br_extract_eval.datasets.pasta import DatasetError, check, fingerprint, load, load_config

EXAMPLE = Path(__file__).parent.parent / "examples" / "minimo"


@pytest.fixture
def ex(tmp_path):
    return Path(shutil.copytree(EXAMPLE, tmp_path / "minimo"))


def write_toml(root: Path, text: str) -> None:
    (root / "dataset.toml").write_text(text, encoding="utf-8")


def test_config_and_schema(ex):
    cfg = load_config(ex)
    assert cfg.name == "exemplo-minimo" and cfg.max_pages == 5
    props = cfg.schemas["cupom"]["properties"]
    assert props["valor_total"]["type"] == ["number", "null"]
    assert props["tipo_documento"]["enum"] == ["NF-e", "NFC-e", None]
    assert "AAAA-MM-DD" in props["data_emissao"]["description"]
    assert props["itens"]["items"]["properties"]["quantidade"]["type"] == ["number", "null"]
    spec = cfg.fields["cupom"]["itens"]
    assert spec.kind == "lista" and spec.params["keys"] == {"valor_total": "moeda"}
    assert cfg.fields["cupom"]["placa"].kind == "placa"  # tipo do plugin
    assert cfg.fields["cupom"]["tipo_documento"].params["sinonimos"]


def test_load_documents_with_markers(ex):
    docs = load(ex)
    assert [d.id for d in docs] == ["posto-a", "posto-b", "posto-c"]
    c = docs[2]
    assert c.ignored == {"placa"} and c.expected["placa"] is None
    assert c.fields["itens"].kind == "lista"
    pytest.importorskip("pypdfium2")
    assert len(c.pages) == 2 and len(docs[0].pages) == 1


def test_resolve_and_fingerprint(ex):
    spec = resolve_dataset(str(ex), "test")
    assert (spec.kind, spec.name, spec.run_label) == ("pasta", "exemplo-minimo", "exemplo-minimo")
    assert spec.manifest()["path"] == ex.as_posix()
    before = fingerprint(ex)
    assert spec.sha256() == before
    (ex / "docs" / "posto-a.png").write_bytes(b"outro")
    assert fingerprint(ex) != before
    assert len(load_dataset(str(ex), "x")) == 3


def test_unknown_dataset_name():
    with pytest.raises(ValueError, match="dataset.toml"):
        resolve_dataset("nao-existe", "test")


def test_anonymous_ids(ex):
    text = (ex / "dataset.toml").read_text(encoding="utf-8")
    write_toml(ex, text.replace("max_paginas = 5", "max_paginas = 5\nids_anonimos = true"))
    assert [d.id for d in load(ex)] == ["doc-0001", "doc-0002", "doc-0003"]


@pytest.mark.parametrize(
    "toml, match",
    [
        ('nome = "x"\n', "tipos"),
        ('nome = "x"\n[tipos.a.campos]\nf = { tipo = "nao_existe" }\n', "desconhecido"),
        ('nome = "x"\n[tipos.a.campos]\nf = { descricao = "sem tipo" }\n', "precisa de 'tipo'"),
        ('nome = "x"\nprompt = "sem chave"\n[tipos.a.campos]\nf = "texto"\n', "{schema}"),
        ('nome = "x"\nplugins = ["falta.py"]\n[tipos.a.campos]\nf = "texto"\n', "plugins"),
        ('nome = "x"\n[tipos.a.campos.l]\ntipo = "lista"\n', "subcampos"),
        ("nome = \n", "TOML inválido"),
    ],
)
def test_invalid_config(ex, toml, match):
    write_toml(ex, toml)
    with pytest.raises(DatasetError, match=match):
        load_config(ex)


def test_csv_gold_multiline_and_problems(tmp_path):
    root = tmp_path / "csv"
    (root / "docs").mkdir(parents=True)
    for name in ("a", "b", "c"):
        (root / "docs" / f"{name}.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    write_toml(
        root,
        'nome = "csv"\n[gabarito]\narquivo = "g.csv"\ncoluna_id = "Arquivo"\n'
        'colunas = { Nome = "nome", Valor = "valor" }\n'
        '[tipos.doc.campos]\nnome = "texto"\nvalor = "moeda"\nobs = "texto"\n',
    )
    (root / "g.csv").write_text(
        'Arquivo,Nome,Valor\na,"Maria\nda Silva","1.234,56"\nb,(?),None\nb,x,1\n,y,2\nz,w,3\n',
        encoding="utf-8",
    )
    res = check(root)
    assert res["documentos"] == 1
    probs = "\n".join(res["problemas"])
    assert "id repetido" in probs and "sem id" in probs and "nenhum arquivo" in probs
    assert "doc.obs não aparece" in probs
    assert res["campos"]["doc.nome"] == {
        "tipo": "texto", "preenchidos": 1, "vazios": 0, "ignorados": 0
    }  # fmt: skip
    with pytest.raises(DatasetError, match="check"):
        load(root)
    (root / "g.csv").write_text(
        'Arquivo,Nome,Valor\na,"Maria\nda Silva","1.234,56"\nb,(?),None\n', encoding="utf-8"
    )
    a, b = load(root)
    assert a.expected["nome"] == "Maria\nda Silva"
    assert b.ignored == {"nome"} and b.expected["valor"] is None


def test_cli_check(ex, capsys):
    assert main(["check", str(ex)]) == 0
    out = capsys.readouterr().out
    assert "3 documentos" in out and "Nenhum problema" in out
    (ex / "docs" / "posto-b.jpg").unlink()
    assert main(["check", str(ex)]) == 1
    write_toml(ex, "nome = 1\n")
    assert main(["check", str(ex)]) == 2


class EchoModel:
    """Devolve o gabarito do documento, com um erro de propósito em posto-b."""

    name = "eco"

    def __init__(self, gold):
        self.gold, self.calls = gold, []

    def extract(self, images, schema, prompt):
        from br_extract_eval.models.base import ExtractionResult

        self.calls.append((len(images), prompt))
        doc_id = next(
            k for k, v in self.gold.items() if v["n_pages"] == len(images) and not v["used"]
        )
        self.gold[doc_id]["used"] = True
        out = dict(self.gold[doc_id]["gabarito"])
        if doc_id == "posto-b":
            out["pagamento"] = ["PIX"]  # lista JSON num conjunto, com um item faltando
            out["itens"] = out["itens"][:1] + [
                {"descricao": "X", "quantidade": 1, "valor_total": 9}
            ]
        return ExtractionResult(out, latency_s=1.0)


def test_run_and_report_on_folder(ex, tmp_path):
    pytest.importorskip("pypdfium2")
    pytest.importorskip("extract_bench")
    from br_extract_eval.report import build_report, to_markdown
    from br_extract_eval.runner import load_run, run

    gold = {}
    for line in (ex / "gabarito.jsonl").read_text(encoding="utf-8").splitlines():
        obj = json.loads(line)
        gold[obj["id"]] = {"gabarito": obj["gabarito"], "used": False,
                           "n_pages": 2 if obj["id"] == "posto-c" else 1}  # fmt: skip
    model = EchoModel(gold)
    spec = resolve_dataset(str(ex), "todos")
    docs = load(ex)
    out = run(model, docs[:2], tmp_path / "run", dataset=spec, prompt_template="P {schema}")
    out = run(model, docs, out, dataset=spec, prompt_template="P {schema}")
    assert all(p.startswith("P {") for _, p in model.calls)
    manifest, records = load_run(out)
    assert manifest["dataset"]["kind"] == "pasta"
    assert records["posto-c"]["pages"] == 2

    rep = build_report(out)
    cup = rep["by_type"]["cupom"]
    assert cup["fields"]["placa"]["n"] == 2  # posto-c ignorado
    assert rep["overall"]["ignored_fields"] == 1
    assert cup["fields"]["pagamento"]["details"] == {"errado:parcial": 1}
    itens = cup["lists"]["itens"]
    assert (itens["n_expected"], itens["n_predicted"], itens["correct"]) == (6, 6, 5)
    assert itens["omitted"] == 1 and itens["invented"] == 1
    md = to_markdown(rep)
    assert "### Lista `itens`" in md and "1 campo ficou fora" in md
    doc_b = next(d for d in rep["docs"] if d["id"] == "posto-b")
    assert doc_b["lists"]["itens"] == {"n_expected": 2, "n_predicted": 2, "correct": 1}
    assert "ADITIVO" not in json.dumps(rep)

    (ex / "gabarito.jsonl").write_text(
        (ex / "gabarito.jsonl").read_text(encoding="utf-8").replace("2026-11-03", "2026-11-04"),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="sha256"):
        build_report(out)
