"""Provedor: Google Gemini (SDK google-genai).

Opções no models.toml:
  temperature       (padrão 0)
  max_tokens        (padrão 2048)
  response_format   "json_schema" (padrão), "json_object" ou "none"
"""

from __future__ import annotations

import time
from collections.abc import Sequence
from typing import Any

from ._common import as_pages, image_mime, parse_json
from .base import ExtractionResult, ModelConfig
from .registry import register


@register("gemini")
class GeminiModel:
    def __init__(self, config: ModelConfig, api_key: str | None, client: Any = None) -> None:
        self.config = config
        self.name = config.name
        opts = config.options
        self.temperature = opts.get("temperature", 0)
        self.max_tokens = opts.get("max_tokens", 2048)
        self.response_format = opts.get("response_format", "json_schema")
        if client is None:
            from google import genai

            client = genai.Client(api_key=api_key)
        self._client = client

    def extract(
        self, images: bytes | Sequence[bytes], schema: dict[str, Any], prompt: str
    ) -> ExtractionResult:
        from google.genai import types

        cfg: dict[str, Any] = {
            "temperature": self.temperature,
            "max_output_tokens": self.max_tokens,
        }
        if self.response_format in ("json_schema", "json_object"):
            cfg["response_mime_type"] = "application/json"
        if self.response_format == "json_schema":
            cfg["response_json_schema"] = schema

        start = time.perf_counter()
        resp = self._client.models.generate_content(
            model=self.config.model,
            contents=[
                *(types.Part.from_bytes(data=p, mime_type=image_mime(p)) for p in as_pages(images)),
                prompt,
            ],
            config=types.GenerateContentConfig(**cfg),
        )
        latency = time.perf_counter() - start

        usage = getattr(resp, "usage_metadata", None)
        tin = getattr(usage, "prompt_token_count", None)
        tout = getattr(usage, "candidates_token_count", None)
        return ExtractionResult(
            output=parse_json(resp.text),
            latency_s=latency,
            input_tokens=tin,
            output_tokens=tout,
            cost_usd=self.config.price.cost(tin, tout) if self.config.price else None,
            raw=resp,
        )
