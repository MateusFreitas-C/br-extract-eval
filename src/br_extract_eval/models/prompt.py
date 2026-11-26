"""Prompt padrão de extração, igual para todos os provedores."""

from __future__ import annotations

import json
from typing import Any

DEFAULT_PROMPT = """Extraia os campos do documento na imagem e responda só com um objeto JSON.

Regras:
- Use exatamente as chaves do schema abaixo.
- Copie os valores como aparecem no documento, sem corrigir nem completar.
- Datas no formato AAAA-MM-DD. Números sem símbolo de moeda, com ponto decimal.
- Se o campo não estiver visível ou legível, use null.

Schema:
{schema}"""


def build_prompt(schema: dict[str, Any], template: str = DEFAULT_PROMPT) -> str:
    return template.format(schema=json.dumps(schema, ensure_ascii=False, indent=2))
