# br-extract-eval

Avaliação campo a campo de extração estruturada em documentos brasileiros (CNH, RG, nota fiscal
ou qualquer conjunto seu, em imagem ou PDF), com comparadores que entendem CPF, CNPJ, datas
dd/mm/aaaa, valores em reais e chave de NF-e, custo e latência por documento, e um modo de
regressão para CI.

```bash
pip install "br-extract-eval[hf,pdf,extractbench]"
```

## Status

| Fase | Entrega | Status |
| --- | --- | --- |
| 1 | Nota de decisão (ExtractBench, licença dos dados) | feito em 26/11/2026 |
| 2 | Comparadores brasileiros e alinhamento de listas, com testes ([nota](docs/fase-2.md)) | feito em 02/12/2026 |
| 3 | Runner com relatório por campo, custo e latência ([nota](docs/fase-3.md)) | feito em 03/12/2026 |
| 4 | Ranking de 3 modelos e modo de regressão ([nota](docs/fase-4.md), [ranking](results/br-doc-test/ranking.md)) | feito em 08/12/2026 |
| 5 | Carregador genérico de documentos, PDF com várias páginas, versão 0.1.0 ([nota](docs/fase-5.md), [ranking da NF-e](results/nfe/ranking.md)) | feito em 09/12/2026; publicação no PyPI pendente |

## Escopo

- **Comparadores brasileiros:** CPF, CNPJ, datas, valores em reais, chave de NF-e, com normalização.
- **Listas e ausências:** alinhamento de itens antes de pontuar; campo omitido ≠ campo inventado.
- **Custo e latência** por documento, ao lado da acurácia.
- **Modo de regressão:** comando para CI que falha se um campo cair além de um limite.
- **Fora do escopo:** o pipeline de extração em si, OCR próprio e interface web.

## Uso

```python
from br_extract_eval.comparators import compare

compare("cpf", "327.774.544-93", "32777454493")  # correto (so_formato)
compare("data", "2024-11-02", "2024-02-11")  # errado (dia_mes_trocados)
compare("cnpj", "11.222.333/0001-81", None)  # omitido
```

Com o ExtractBench (`pip install "br-extract-eval[extractbench]"`), as métricas `br_*` e
`br_lista` entram no registro dele, e `evaluate` não aborta o documento por tipo errado:

```python
from br_extract_eval.extractbench import evaluate, list_schema, schema_from_kinds

schema = schema_from_kinds(
    {
        "chave_acesso": "chave_nfe",
        "data_emissao": "data",
        "valor_total": "moeda",
        "itens": list_schema(
            {"descricao": "texto", "quantidade": "quantidade", "valor_total": "moeda"},
            keys={"valor_total": "moeda"},
            text_key="descricao",
        ),
    }
)
resultado = evaluate(schema, gabarito, saida_do_modelo)
resultado.fields["data_emissao"]  # FieldResult(outcome, kind, detail)
resultado.lists["itens"]  # precisão, revocação, F1, pares, omitidos, inventados
```

### Avaliar seus próprios documentos

Um conjunto é uma pasta com os documentos, um gabarito e um `dataset.toml` que diz o tipo de cada
campo. Não é preciso escrever código:

```
meu-conjunto/
  dataset.toml
  gabarito.jsonl      # ou gabarito.csv
  docs/               # PNG, JPEG ou PDF (várias páginas viram várias imagens na mesma chamada)
```

```toml
nome = "minhas-notas"

[leitura]
max_paginas = 10            # PDFs maiores são cortados (o relatório conta quantos)
ids_anonimos = true         # os ids viram doc-0001, doc-0002... nas saídas e no relatório

[gabarito]
ignorar = ["(?)"]           # valor marcado como incerto sai da conta naquele documento

[tipos.nfe.campos]
chave_acesso = { tipo = "chave_nfe" }
emitente = { tipo = "texto", similaridade = "tokens", threshold = 0.8 }
data_emissao = "data"
valor_total = "moeda"
desconto = { tipo = "moeda", zero_e_vazio = true }

[tipos.nfe.campos.tipo_documento]
tipo = "enum"
valores = ["NF-e", "NFC-e"]
sinonimos = { "NFC-e" = ["cupom fiscal"] }

[tipos.nfe.campos.itens]
tipo = "lista"
chaves = ["valor_total"]    # pareamento dos itens antes de pontuar
texto = "descricao"
subcampos = { descricao = "texto", quantidade = "quantidade", valor_total = "moeda" }
```

```bash
br-extract-eval check meu-conjunto                     # confere arquivos, ids e marcadores
br-extract-eval run --model qwen-hf --dataset meu-conjunto [--prompt meu-prompt.txt]
br-extract-eval report outputs/minhas-notas/qwen-hf
```

O schema enviado ao modelo é gerado do `dataset.toml`. O gabarito pode ser JSONL (um documento
por linha, aceita listas) ou CSV (uma coluna por campo). Um tipo de campo que a biblioteca não
tem entra por um plugin local (`plugins = ["tipos.py"]`, que chama `register_kind`). Exemplo
completo, com dados fictícios e um PDF de duas páginas: [`examples/minimo`](examples/minimo).

| Tipo | Compara | Diagnóstico do erro |
| --- | --- | --- |
| `cpf`, `cnpj`, `cpf_cnpj`, `chave_nfe`, `nif` | só os dígitos | `dv_invalido` |
| `data` | a data, em qualquer formato comum | `dia_mes_trocados`, `tipo_invalido` |
| `moeda`, `quantidade`, `inteiro` | o número, com tolerância | `tipo_invalido` |
| `identificador` | letras e dígitos, sem pontuação | |
| `texto` | sem acento, pontuação e caixa; `threshold` e `similaridade = "tokens"` para aproximado | |
| `enum` | o valor, com `sinonimos` opcionais | |
| `conjunto` | os itens de "a, b; c", em qualquer ordem, com `sinonimos` | `parcial` |
| `lista` | itens alinhados antes de pontuar: precisão, revocação e F1 | itens omitidos e inventados |

### Rodar um modelo e gerar o relatório

```bash
br-extract-eval run --model qwen-hf --dataset br-doc --split test   # grava em outputs/br-doc-test/qwen-hf/
br-extract-eval report outputs/br-doc-test/qwen-hf                  # report.md e report.json
```

`run` grava a saída, a latência, os tokens e o custo de cada documento, e retoma de onde parou
(`--retry-errors` refaz só os que falharam). `report` relê o gabarito, aplica as correções
revisadas de `data/corrections/`, passa os campos para nomes canônicos (`nome_completo` e
`titular` viram `nome`) e mostra, por tipo de documento e por campo, o acerto com IC 95% por
bootstrap, os erros de leitura separados dos de estrutura, e o custo por mil documentos com a data
do preço. Exemplo: [Qwen3-VL-8B no teste do br-doc](results/br-doc-test/qwen-hf/report.md).

### Comparar modelos

```bash
br-extract-eval rank results/br-doc-test/qwen-hf results/br-doc-test/qwen-hf-235b \
    results/br-doc-test/gemma-hf --out results/br-doc-test
```

O ranking compara os modelos nos mesmos documentos: acerto geral, por tipo e por campo, custo e
latência, e a diferença para o primeiro com IC 95% pareado. Uma diferença dentro do ruído aparece
como empate. Resultado atual: [ranking no teste do br-doc](results/br-doc-test/ranking.md).

### Usar no CI (modo de regressão)

```bash
br-extract-eval regress results/br-doc-test/qwen-hf outputs/br-doc-test/qwen-hf --max-drop 0.02
```

Compara uma rodada nova (outro prompt, outra versão do modelo, outro pós-processamento) com um
baseline versionado, documento a documento. Um campo, um tipo de documento ou o total **regride**
quando o acerto cai mais que `--max-drop` **e** o IC 95% pareado da diferença fica todo abaixo de
zero: a variação normal entre duas rodadas do mesmo modelo não derruba o CI. `--ignore-ci` usa só o
limite. Código de saída: 0 sem regressão, 1 com regressão, 2 rodadas não comparáveis (dataset,
correções do gabarito ou documentos diferentes). Exemplo de job:

```yaml
- run: br-extract-eval run --model meu-modelo --dataset br-doc --split test
- run: br-extract-eval report outputs/br-doc-test/meu-modelo
- run: br-extract-eval regress results/br-doc-test/meu-modelo outputs/br-doc-test/meu-modelo --out regress
```

## Modelos

Qualquer modelo entra por configuração. Copie `models.example.toml` para `models.toml` e
`.env.example` para `.env`:

```toml
[models.qwen-hf]
provider = "huggingface"            # huggingface | openai | gemini | local
model = "Qwen/Qwen2.5-VL-7B-Instruct"
api_key_env = "HF_TOKEN"            # nome da variável, nunca a chave
price_per_mtok = { input = 0.25, output = 0.75 }   # US$ por milhão de tokens (opcional)
price_date = 2026-12-03                            # quando o preço foi conferido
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
