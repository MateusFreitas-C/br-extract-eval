# br-extract-eval

[![PyPI](https://img.shields.io/pypi/v/br-extract-eval)](https://pypi.org/project/br-extract-eval/)
[![Python](https://img.shields.io/pypi/pyversions/br-extract-eval)](https://pypi.org/project/br-extract-eval/)
[![CI](https://github.com/MateusFreitas-C/br-extract-eval/actions/workflows/ci.yml/badge.svg)](https://github.com/MateusFreitas-C/br-extract-eval/actions/workflows/ci.yml)
[![Licença](https://img.shields.io/pypi/l/br-extract-eval)](https://github.com/MateusFreitas-C/br-extract-eval/blob/main/LICENSE)

Avaliação campo a campo de extração estruturada (LLM e modelos de visão) em documentos
brasileiros: CNH, RG, nota fiscal ou qualquer conjunto seu, em imagem ou PDF. Os comparadores
entendem CPF, CNPJ, chave de NF-e, datas dd/mm/aaaa e valores em reais. O relatório separa erro de
leitura de erro de estrutura e mostra custo e latência por documento. Um modo de regressão trava o
CI quando um campo piora.

*Field-level evaluation of structured extraction on Brazilian documents (IDs, invoices, any
folder of images or PDFs), with Brazil-aware comparators, cost and latency, and a CI regression
mode. Docs are in Portuguese.*

## Resultado

O melhor modelo num conjunto pode ser o pior no outro. Três modelos abertos, mesmo prompt:

| Modelo | CNH, RG e faturas (81 docs) | NF-e: cabeçalho (67 páginas) | NF-e: itens, F1 |
| --- | --- | --- | --- |
| Gemma 4 31B | **86%** | 61% | 58% |
| Qwen3-VL-235B | 72% | **84%** | **89%** |
| Qwen3-VL-8B | 70% | 78% | 59% |

Acerto por campo, com IC 95% por bootstrap. Rankings completos:
[br-doc](https://github.com/MateusFreitas-C/br-extract-eval/blob/main/results/br-doc-test/ranking.md)
e [NF-e](https://github.com/MateusFreitas-C/br-extract-eval/blob/main/results/nfe/ranking.md)
(conjunto privado, só agregados). Por isso vale rodar nos seus próprios documentos antes de
escolher o modelo.

## Instalação

```bash
pip install "br-extract-eval[hf,pdf,extractbench]"
```

Python 3.11 ou mais novo. Os extras escolhem o que instalar:

| Extra | Para quê |
| --- | --- |
| `extractbench` | `report` e a avaliação (usa o [ExtractBench](https://pypi.org/project/extract-bench/)); instale sempre |
| `hf` | modelos pelo Hugging Face Inference Providers |
| `openai` | API da OpenAI e servidores compatíveis (Ollama, vLLM, LM Studio) |
| `gemini` | Google Gemini |
| `pdf` | documentos em PDF e redução de imagens grandes |
| `data` | o conjunto público br-doc (parquet) |
| `all` | tudo acima |

## Início rápido

O exemplo [`examples/minimo`](https://github.com/MateusFreitas-C/br-extract-eval/tree/main/examples/minimo)
tem três cupons fictícios (PNG, JPEG e um PDF de duas páginas). Ele está no repositório, não no
pacote:

```bash
git clone https://github.com/MateusFreitas-C/br-extract-eval && cd br-extract-eval
pip install "br-extract-eval[hf,pdf,extractbench]"
br-extract-eval check examples/minimo        # confere o conjunto sem chamar modelo
```

Para rodar um modelo, crie um `models.toml` na pasta atual e ponha a chave numa variável de
ambiente (ou num `.env` na mesma pasta):

```toml
[models.gemma-hf]
provider = "huggingface"
model = "google/gemma-4-31B-it"
api_key_env = "HF_TOKEN"
```

```bash
export HF_TOKEN=hf_...
br-extract-eval run --model gemma-hf --dataset examples/minimo
br-extract-eval report outputs/exemplo-minimo/gemma-hf   # grava report.md e report.json
```

## Avaliar seus próprios documentos

Um conjunto é uma pasta com os documentos, um gabarito e um `dataset.toml` que diz o tipo de cada
campo. Não é preciso escrever código:

```
meu-conjunto/
  dataset.toml
  gabarito.jsonl      # ou gabarito.csv
  docs/               # PNG, JPEG ou PDF, com o id no nome: nota-01.pdf, nota-02.png...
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

Gabarito JSONL, um documento por linha:

```json
{"id": "nota-01", "tipo": "nfe", "gabarito": {"data_emissao": "02/11/2024", "valor_total": "R$ 15,90", "tipo_documento": "NFC-e", "itens": [{"descricao": "CAFE 500G", "quantidade": 1, "valor_total": 15.9}]}}
```

```bash
br-extract-eval check meu-conjunto
br-extract-eval run --model gemma-hf --dataset meu-conjunto [--prompt meu-prompt.txt]
br-extract-eval report outputs/minhas-notas/gemma-hf
```

O schema enviado ao modelo é gerado do `dataset.toml`. O gabarito também pode ser CSV, com uma
coluna por campo (sem listas). Um tipo de campo que a biblioteca não tem entra por um plugin local
(`plugins = ["tipos.py"]`). Todas as opções estão na
[referência](https://github.com/MateusFreitas-C/br-extract-eval/blob/main/docs/referencia.md).

| Tipo | Compara | Diagnóstico do erro |
| --- | --- | --- |
| `cpf`, `cnpj`, `cpf_cnpj`, `chave_nfe`, `nif` | só os dígitos | `dv_invalido` |
| `data` | a data, em qualquer formato comum | `dia_mes_trocados`, `tipo_invalido` |
| `moeda`, `quantidade`, `inteiro` | o número, com tolerância | `tipo_invalido` |
| `identificador` | letras e dígitos, sem pontuação | |
| `texto` | sem acento, pontuação e caixa; aproximado com `threshold` e `similaridade = "tokens"` | |
| `enum` | o valor, com `sinonimos` opcionais | |
| `conjunto` | os itens de "a, b; c", em qualquer ordem, com `sinonimos` | `parcial` |
| `lista` | itens alinhados antes de pontuar: precisão, revocação e F1 | itens omitidos e inventados |

## O que o relatório mostra

`run` grava a saída, a latência, os tokens e o custo de cada documento, e retoma de onde parou
(`--retry-errors` refaz só os que falharam). `report` mostra, por tipo de documento e por campo:

- o acerto com IC 95% por bootstrap de documentos;
- os erros de leitura (dígito errado, dia e mês trocados) separados dos de estrutura (campo
  omitido, inventado ou no lugar do vizinho);
- precisão, revocação e F1 dos itens de lista;
- o custo por mil documentos, com a data do preço, e a latência p50 e p95.

Exemplo: [Qwen3-VL-235B na NF-e](https://github.com/MateusFreitas-C/br-extract-eval/blob/main/results/nfe/qwen-hf-235b/report.md).

## Comparar modelos e usar no CI

```bash
br-extract-eval rank results/gemma-hf results/qwen-hf --out results     # ranking.md e ranking.json
br-extract-eval regress results/baseline outputs/nova-rodada --max-drop 0.02
```

`rank` compara os modelos nos mesmos documentos, com a diferença para o primeiro em IC 95%
pareado; uma diferença dentro do ruído aparece como empate.

`regress` compara uma rodada nova (outro prompt, outra versão do modelo) com um baseline
versionado. Um campo, um tipo ou o total **regride** quando o acerto cai mais que `--max-drop`
**e** o IC 95% pareado da diferença fica todo abaixo de zero, então a variação normal entre duas
rodadas não derruba o CI. Código de saída: 0 sem regressão, 1 com regressão, 2 rodadas não
comparáveis.

```yaml
- run: br-extract-eval run --model meu-modelo --dataset meu-conjunto
- run: br-extract-eval report outputs/minhas-notas/meu-modelo
- run: br-extract-eval regress baseline/meu-modelo outputs/minhas-notas/meu-modelo --out regress
```

## Usar como biblioteca

```python
from br_extract_eval.comparators import compare

compare("cpf", "327.774.544-93", "32777454493")  # correto (so_formato)
compare("data", "2024-11-02", "2024-02-11")  # errado (dia_mes_trocados)
compare("cnpj", "11.222.333/0001-81", None)  # omitido
```

Com o extra `extractbench`, as métricas `br_*` e `br_lista` entram no registro do ExtractBench,
e `evaluate` avalia um documento inteiro sem abortar por tipo errado:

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

## Modelos

Cada bloco do `models.toml` é um modelo, escolhido com `--model`. O arquivo é lido da pasta atual
(ou de `--config`), e as chaves vêm de variáveis de ambiente ou de um `.env` na pasta atual:

```toml
[models.qwen-hf]
provider = "huggingface"            # huggingface | openai | gemini | local
model = "Qwen/Qwen3-VL-8B-Instruct"
api_key_env = "HF_TOKEN"            # nome da variável, nunca a chave
price_per_mtok = { input = 0.25, output = 0.75 }   # US$ por milhão de tokens (opcional)
price_date = 2026-12-03                            # quando o preço foi conferido
max_tokens = 6000

[models.ollama]
provider = "local"                  # qualquer servidor compatível com a API da OpenAI
model = "qwen2.5vl:7b"
base_url = "http://localhost:11434/v1"
```

`br-extract-eval models` lista os modelos configurados. As opções de cada provedor estão na
[referência](https://github.com/MateusFreitas-C/br-extract-eval/blob/main/docs/referencia.md#modelstoml).

## Documentação

- [Referência](https://github.com/MateusFreitas-C/br-extract-eval/blob/main/docs/referencia.md):
  `dataset.toml`, gabarito, comandos e `models.toml`.
- [Dados](https://github.com/MateusFreitas-C/br-extract-eval/blob/main/data/README.md): o
  conjunto público br-doc, as correções do gabarito e como montar um conjunto privado.
- [Changelog](https://github.com/MateusFreitas-C/br-extract-eval/blob/main/CHANGELOG.md).
- Notas de desenvolvimento, com as decisões e os números de cada fase:
  [1](https://github.com/MateusFreitas-C/br-extract-eval/blob/main/docs/decisao-semana-1.md)
  (ExtractBench e licença dos dados),
  [2](https://github.com/MateusFreitas-C/br-extract-eval/blob/main/docs/fase-2.md)
  (comparadores e listas),
  [3](https://github.com/MateusFreitas-C/br-extract-eval/blob/main/docs/fase-3.md)
  (runner e relatório),
  [4](https://github.com/MateusFreitas-C/br-extract-eval/blob/main/docs/fase-4.md)
  (ranking e regressão),
  [5](https://github.com/MateusFreitas-C/br-extract-eval/blob/main/docs/fase-5.md)
  (carregador genérico, PDF e NF-e).

## Desenvolvimento

```bash
git clone https://github.com/MateusFreitas-C/br-extract-eval && cd br-extract-eval
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,all]"
ruff check . && ruff format --check . && pytest
```

Um provedor novo é uma classe com `@register("nome")` em `src/br_extract_eval/models/`; um tipo
de campo novo, um `register_kind` em `br_extract_eval.comparators`.

## Licença

Código sob Apache-2.0. Os dados têm licenças próprias; ver
[`data/README.md`](https://github.com/MateusFreitas-C/br-extract-eval/blob/main/data/README.md).
