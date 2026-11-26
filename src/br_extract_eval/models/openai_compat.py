"""Provedor: API da OpenAI e servidores compatíveis (Ollama, vLLM, LM Studio via base_url).

Opções no models.toml:
  temperature      (padrão 0)
  max_tokens       (padrão 2048)
  response_format  "json_schema" (padrão em openai), "json_object" (padrão em local) ou "none"
"""

from __future__ import annotations

import time
from typing import Any

from ._common import data_url, parse_json
from .base import ExtractionResult, ModelConfig
from .registry import register


@register("openai", "local")
class OpenAICompatModel:
    def __init__(self, config: ModelConfig, api_key: str | None, client: Any = None) -> None:
        self.config = config
        self.name = config.name
        opts = config.options
        self.temperature = opts.get("temperature", 0)
        self.max_tokens = opts.get("max_tokens", 2048)
        default_fmt = "json_schema" if config.provider == "openai" else "json_object"
        self.response_format = opts.get("response_format", default_fmt)
        if client is None:
            from openai import OpenAI

            # Servidores locais costumam ignorar a chave, mas o SDK exige uma.
            client = OpenAI(api_key=api_key or "not-needed", base_url=config.base_url)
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
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": data_url(image)}},
                    ],
                }
            ],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        if (fmt := self._format(schema)) is not None:
            kwargs["response_format"] = fmt

        start = time.perf_counter()
        resp = self._client.chat.completions.create(**kwargs)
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
