# br-extract-eval

Avaliação campo a campo de extração estruturada em documentos brasileiros (CNH, RG, nota fiscal),
com comparadores que entendem CPF, CNPJ, datas dd/mm/aaaa, valores em reais e chave de NF-e,
custo e latência por documento, e um modo de regressão para CI.

## Status

| Semana | Entrega | Status |
| --- | --- | --- |
| 1 | Nota de decisão (ExtractBench, licença dos dados) | feito em 26/11/2026 |
| 2 | Comparadores brasileiros e alinhamento de listas, com testes | pendente |
| 3 | Runner com relatório por campo, custo e latência | pendente |
| 4 | Ranking de 3–4 modelos e modo de regressão | pendente |
| 5 | Versão 0.1.0 no PyPI e post | pendente |

## Escopo

- **Comparadores brasileiros:** CPF, CNPJ, datas, valores em reais, chave de NF-e, com normalização.
- **Listas e ausências:** alinhamento de itens antes de pontuar; campo omitido ≠ campo inventado.
- **Custo e latência** por documento, ao lado da acurácia.
- **Modo de regressão:** comando para CI que falha se um campo cair além de um limite.
- **Fora do escopo:** o pipeline de extração em si, OCR próprio e interface web.

## Modelos

Qualquer modelo entra por configuração. Copie `models.example.toml` para `models.toml` e
`.env.example` para `.env`:

```toml
[models.qwen-hf]
provider = "huggingface"            # huggingface | openai | gemini | local
model = "Qwen/Qwen2.5-VL-7B-Instruct"
api_key_env = "HF_TOKEN"            # nome da variável, nunca a chave
```

`local` aceita qualquer servidor compatível com a API da OpenAI (Ollama, vLLM, LM Studio) via
`base_url`. Um provedor novo é uma classe com `@register("nome")` em
`src/br_extract_eval/models/`.

## Desenvolvimento

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"          # + [openai], [hf], [gemini] ou [all] conforme o provedor
ruff check . && pytest
br-extract-eval models
```

## Licença

Código sob Apache-2.0. Os dados têm licenças próprias; ver `data/README.md`.
