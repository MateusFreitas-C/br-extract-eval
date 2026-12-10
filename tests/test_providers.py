"""Provedores testados com clientes falsos: verifica a requisição montada e o parse da resposta."""

from types import SimpleNamespace as NS

import pytest

from br_extract_eval.models._common import ParseError, data_url, image_mime, parse_json
from br_extract_eval.models.config import _parse
from br_extract_eval.models.gemini import GeminiModel
from br_extract_eval.models.huggingface import HuggingFaceModel
from br_extract_eval.models.openai_compat import OpenAICompatModel

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 10
JPG = b"\xff\xd8\xff" + b"0" * 10
SCHEMA = {"type": "object", "properties": {"cpf": {"type": "string"}}}


def chat_response(content, pt=100, ct=20):
    return NS(
        choices=[NS(message=NS(content=content))],
        usage=NS(prompt_tokens=pt, completion_tokens=ct),
    )


class FakeChat:
    def __init__(self, content):
        self.content, self.calls = content, []

    def create(self, **kw):  # openai: client.chat.completions.create
        self.calls.append(kw)
        return chat_response(self.content)

    def chat_completion(self, **kw):  # huggingface: client.chat_completion
        self.calls.append(kw)
        return chat_response(self.content)


def openai_client(content):
    chat = FakeChat(content)
    return NS(chat=NS(completions=chat)), chat


def test_mime_and_data_url():
    assert image_mime(PNG) == "image/png"
    assert image_mime(JPG) == "image/jpeg"
    assert data_url(JPG).startswith("data:image/jpeg;base64,")


@pytest.mark.parametrize(
    "text",
    ['{"a": 1}', '```json\n{"a": 1}\n```', 'Aqui está:\n{"a": 1}\nPronto.'],
)
def test_parse_json_tolerant(text):
    assert parse_json(text) == {"a": 1}


def test_parse_json_leading_zero():
    text = '{"serie": 001, "n": [007, 0.5], "t": "a: 001, b", "v": 0}'
    assert parse_json(text) == {"serie": "001", "n": ["007", 0.5], "t": "a: 001, b", "v": 0}


@pytest.mark.parametrize("text", ["", None, "sem json", "[1, 2]"])
def test_parse_json_errors(text):
    with pytest.raises(ParseError):
        parse_json(text)


def test_openai_request_and_cost():
    cfg = _parse(
        "gpt",
        {
            "provider": "openai",
            "model": "gpt-x",
            "price_per_mtok": {"input": 1.0, "output": 2.0},
        },
    )
    client, chat = openai_client('{"cpf": "123"}')
    r = OpenAICompatModel(cfg, "k", client=client).extract(PNG, SCHEMA, "extraia")
    call = chat.calls[0]
    assert call["model"] == "gpt-x"
    assert call["temperature"] == 0
    assert call["response_format"]["type"] == "json_schema"
    assert call["response_format"]["json_schema"]["schema"] == SCHEMA
    content = call["messages"][0]["content"]
    assert content[0] == {"type": "text", "text": "extraia"}
    assert content[1]["image_url"]["url"].startswith("data:image/png;base64,")
    assert r.output == {"cpf": "123"}
    assert (r.input_tokens, r.output_tokens) == (100, 20)
    assert r.cost_usd == pytest.approx((100 * 1 + 20 * 2) / 1e6)
    assert r.latency_s >= 0


def test_local_defaults_to_json_object_and_no_cost():
    cfg = _parse("l", {"provider": "local", "model": "q", "base_url": "http://h/v1"})
    client, chat = openai_client('{"cpf": null}')
    r = OpenAICompatModel(cfg, None, client=client).extract(PNG, SCHEMA, "p")
    assert chat.calls[0]["response_format"] == {"type": "json_object"}
    assert r.cost_usd is None


def test_response_format_none_omits_field():
    cfg = _parse("l", {"provider": "local", "model": "q", "response_format": "none"})
    client, chat = openai_client('{"cpf": "1"}')
    OpenAICompatModel(cfg, None, client=client).extract(PNG, SCHEMA, "p")
    assert "response_format" not in chat.calls[0]


def test_huggingface_request():
    cfg = _parse("hf", {"provider": "huggingface", "model": "Qwen/X", "max_tokens": 512})
    chat = FakeChat('```json\n{"cpf": "9"}\n```')
    r = HuggingFaceModel(cfg, "k", client=chat).extract(JPG, SCHEMA, "p")
    call = chat.calls[0]
    assert call["model"] == "Qwen/X"
    assert call["max_tokens"] == 512
    assert "response_format" not in call
    assert call["messages"][0]["content"][0]["image_url"]["url"].startswith("data:image/jpeg")
    assert r.output == {"cpf": "9"}


class FakeGemini:
    def __init__(self, text):
        self.text, self.calls = text, []
        self.models = self

    def generate_content(self, **kw):
        self.calls.append(kw)
        return NS(
            text=self.text,
            usage_metadata=NS(prompt_token_count=300, candidates_token_count=40),
        )


def test_gemini_request():
    cfg = _parse("g", {"provider": "gemini", "model": "gemini-x", "temperature": 0.2})
    fake = FakeGemini('{"cpf": "5"}')
    r = GeminiModel(cfg, "k", client=fake).extract(PNG, SCHEMA, "p")
    call = fake.calls[0]
    assert call["model"] == "gemini-x"
    part, prompt = call["contents"]
    assert part.inline_data.mime_type == "image/png"
    assert prompt == "p"
    assert call["config"].response_mime_type == "application/json"
    assert call["config"].response_json_schema == SCHEMA
    assert call["config"].temperature == 0.2
    assert r.output == {"cpf": "5"}
    assert (r.input_tokens, r.output_tokens) == (300, 40)


def test_huggingface_bill_to_passed_to_client(monkeypatch):
    import huggingface_hub

    seen = {}

    class FakeInferenceClient:
        def __init__(self, **kw):
            seen.update(kw)

    monkeypatch.setattr(huggingface_hub, "InferenceClient", FakeInferenceClient)
    cfg = _parse("hf", {"provider": "huggingface", "model": "Q", "hf_bill_to": "minha-org"})
    HuggingFaceModel(cfg, "k")
    assert seen["bill_to"] == "minha-org"
    assert seen["provider"] == "auto"


def test_several_pages_become_several_image_parts():
    pages = [PNG, JPG, PNG]
    hf_chat = FakeChat('{"cpf": "1"}')
    cfg = _parse("hf", {"provider": "huggingface", "model": "Qwen/X"})
    HuggingFaceModel(cfg, "k", client=hf_chat).extract(pages, SCHEMA, "p")
    content = hf_chat.calls[0]["messages"][0]["content"]
    assert [c["type"] for c in content] == ["image_url"] * 3 + ["text"]
    assert content[1]["image_url"]["url"].startswith("data:image/jpeg")

    client, chat = openai_client('{"cpf": "1"}')
    cfg = _parse("gpt", {"provider": "openai", "model": "gpt-x"})
    OpenAICompatModel(cfg, "k", client=client).extract(pages, SCHEMA, "p")
    assert [c["type"] for c in chat.calls[0]["messages"][0]["content"]] == ["text"] + [
        "image_url"
    ] * 3

    fake = FakeGemini('{"cpf": "1"}')
    cfg = _parse("g", {"provider": "gemini", "model": "gemini-x"})
    GeminiModel(cfg, "k", client=fake).extract(pages, SCHEMA, "p")
    *parts, prompt = fake.calls[0]["contents"]
    assert [p.inline_data.mime_type for p in parts] == ["image/png", "image/jpeg", "image/png"]
    assert prompt == "p"


def test_no_pages_is_an_error():
    cfg = _parse("hf", {"provider": "huggingface", "model": "Qwen/X"})
    with pytest.raises(ValueError, match="sem páginas"):
        HuggingFaceModel(cfg, "k", client=FakeChat("{}")).extract([], SCHEMA, "p")
