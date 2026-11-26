"""Provedor: Hugging Face Inference Providers.

Opções no models.toml:
  hf_provider      roteamento do HF ("auto", "together", "nebius", "hf-inference"...); padrão "auto"
  hf_bill_to       organização do HF que paga as chamadas (header X-HF-Bill-To); padrão: o usuário
  temperature      (padrão 0)
  max_tokens       (padrão 2048)
  response_format  "none" (padrão), "json_object" ou "json_schema" — o suporte varia por provedor
"""

from __future__ import annotations

import time
from typing import Any

from ._common import data_url, parse_json
from .base import ExtractionResult, ModelConfig
from .registry import register


@register("huggingface")
class HuggingFaceModel:
    def __init__(self, config: ModelConfig, api_key: str | None, client: Any = None) -> None:
        self.config = config
        self.name = config.name
        opts = config.options
        self.temperature = opts.get("temperature", 0)
        self.max_tokens = opts.get("max_tokens", 2048)
        self.response_format = opts.get("response_format", "none")
        if client is None:
            from huggingface_hub import InferenceClient

            client = InferenceClient(
                provider=opts.get("hf_provider", "auto"),
                api_key=api_key,
                base_url=config.base_url,
                bill_to=opts.get("hf_bill_to"),
            )
        self._client = client

    def _format(self, schema: dict[str, Any]) -> dict[str, Any] | None:
        if self.response_format == "json_schema":
            return {
                "type": "json_schema",
                "json_schema": {"name": "extraction", "schema": schema, "strict": False},
            }
        if self.response_format == "json_object":
            return {"type": "json_object"}
        return None

    def extract(self, image: bytes, schema: dict[str, Any], prompt: str) -> ExtractionResult:
        kwargs: dict[str, Any] = {
            "model": self.config.model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": data_url(image)}},
                        {"type": "text", "text": prompt},
                    ],
                }
            ],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        if (fmt := self._format(schema)) is not None:
            kwargs["response_format"] = fmt

        start = time.perf_counter()
        resp = self._client.chat_completion(**kwargs)
        latency = time.perf_counter() - start

        usage = getattr(resp, "usage", None)
        tin = getattr(usage, "prompt_tokens", None)
        tout = getattr(usage, "completion_tokens", None)
        return ExtractionResult(
            output=parse_json(resp.choices[0].message.content),
            latency_s=latency,
            input_tokens=tin,
            output_tokens=tout,
            cost_usd=self.config.price.cost(tin, tout) if self.config.price else None,
            raw=resp,
        )
