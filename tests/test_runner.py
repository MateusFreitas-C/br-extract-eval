import json

import pytest

from br_extract_eval.datasets import load_dataset, resolve_dataset
from br_extract_eval.models import ExtractionResult
from br_extract_eval.models.config import _parse
from br_extract_eval.runner import MANIFEST, load_run, run


class FakeModel:
    """Devolve as saídas na ordem das chamadas; uma Exception na lista vira erro do modelo."""

    def __init__(self, outputs, *, price=None):
        block = {"provider": "huggingface", "model": "fake/vl", "hf_bill_to": "ORG-SECRETA"}
        if price:
            block |= {"price_per_mtok": price, "price_date": "2026-12-03"}
        self.config = _parse("fake", block)
        self.name = "fake"
        self.outputs = list(outputs)
        self.calls = 0

    def extract(self, image, schema, prompt):
        self.calls += 1
        out = self.outputs.pop(0)
        if isinstance(out, Exception):
            raise out
        cost = self.config.price.cost(800, 100) if self.config.price else None
        return ExtractionResult(out, latency_s=0.5 * self.calls, input_tokens=800,
                                output_tokens=100, cost_usd=cost)  # fmt: skip


def test_run_writes_records_and_manifest(br_doc_dir, tmp_path):
    docs = load_dataset("br-doc", "test", data_dir=br_doc_dir, limit=2)
    model = FakeModel([{"nome_completo": "x"}, RuntimeError("timeout")])
    spec = resolve_dataset("br-doc", "test", br_doc_dir)
    out = run(model, docs, tmp_path / "run", dataset=spec, retries=0)

    manifest, records = load_run(out)
    assert set(records) == {"test-0000", "test-0001"}
    assert records["test-0000"]["output"] == {"nome_completo": "x"}
    assert records["test-0001"]["output"] is None
    assert "timeout" in records["test-0001"]["error"]
    assert manifest["n_docs"] == 2
    assert manifest["dataset"]["name"] == "br-doc" and len(manifest["dataset"]["sha256"]) == 64
    assert manifest["model"]["model"] == "fake/vl"
    # a conta de cobrança não vai para o manifesto
    assert "ORG-SECRETA" not in (out / MANIFEST).read_text()


def test_run_resumes_and_retries_errors(br_doc_dir, tmp_path):
    docs = load_dataset("br-doc", "test", data_dir=br_doc_dir, limit=2)
    out = tmp_path / "run"
    run(FakeModel([{"a": 1}, RuntimeError("x")]), docs, out, retries=0)

    again = FakeModel([])
    run(again, docs, out)
    assert again.calls == 0  # nada pendente

    retry = FakeModel([{"a": 2}])
    run(retry, docs, out, retry_errors=True)
    assert retry.calls == 1
    _, records = load_run(out)
    assert records["test-0001"]["output"] == {"a": 2}
    assert json.loads((out / MANIFEST).read_text())["sessions"][-1]["n_called"] == 1


def test_run_refuses_other_prompt(br_doc_dir, tmp_path):
    docs = load_dataset("br-doc", "test", data_dir=br_doc_dir, limit=1)
    out = tmp_path / "run"
    run(FakeModel([{}]), docs, out)
    with pytest.raises(ValueError, match="outro prompt"):
        run(FakeModel([{}]), docs, out, prompt_template="Outro prompt {schema}")


def test_price_date_is_parsed():
    block = {"provider": "openai", "model": "x", "price_per_mtok": {"input": 1, "output": 2}}
    cfg = _parse("m", block | {"price_date": "2026-12-03"})
    assert cfg.price.date == "2026-12-03"
    assert "price_date" not in cfg.options


def test_run_retries_api_errors_but_not_parse_errors(br_doc_dir, tmp_path):
    from br_extract_eval.models._common import ParseError

    docs = load_dataset("br-doc", "test", data_dir=br_doc_dir, limit=2)
    model = FakeModel([RuntimeError("429 Too Many Requests"), {"a": 1}, ParseError("sem JSON")])
    out = run(model, docs, tmp_path / "run", retries=2, backoff_s=0)
    _, records = load_run(out)
    assert records["test-0000"]["output"] == {"a": 1}
    assert records["test-0000"]["attempts"] == 2
    assert records["test-0001"]["attempts"] == 1  # sem JSON é resultado, não falha de API
    assert records["test-0001"]["error"].startswith("ParseError")
