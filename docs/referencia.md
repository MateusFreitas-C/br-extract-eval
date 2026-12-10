# Referência

- [Conjunto em pasta (`dataset.toml`)](#conjunto-em-pasta-datasettoml)
- [Gabarito](#gabarito)
- [Tipos de campo](#tipos-de-campo)
- [Tipos próprios por plugin](#tipos-próprios-por-plugin)
- [Comandos](#comandos)
- [`models.toml`](#modelstoml)

## Conjunto em pasta (`dataset.toml`)

```
meu-conjunto/
  dataset.toml
  gabarito.jsonl      # ou gabarito.csv
  docs/               # PNG, JPEG, GIF, WebP ou PDF
  tipos.py            # opcional: plugin com tipos de campo próprios
```

### Chaves de primeiro nível

| Chave | Obrigatória | O que faz |
| --- | --- | --- |
| `nome` | sim | nome do conjunto; vira a pasta das saídas (`outputs/<nome>/<modelo>/`) |
| `plugins` | não | arquivos `.py`, relativos à pasta, importados antes de ler os campos |
| `prompt` | não | texto do prompt, com `{schema}` onde entra o schema |
| `prompt_arquivo` | não | o mesmo, lido de um arquivo da pasta |

O prompt usado é, nesta ordem: `run --prompt`, o do `dataset.toml`, o padrão da biblioteca.

### `[leitura]`

| Chave | Padrão | O que faz |
| --- | --- | --- |
| `dpi` | 150 | resolução da renderização de PDF |
| `max_paginas` | sem limite | páginas enviadas por documento; o relatório conta os documentos cortados |
| `lado_max` | sem limite | reduz (JPEG) imagens e páginas com lado maior que isso, em pixels |
| `ids_anonimos` | `false` | os ids viram `doc-0001`, `doc-0002`... na ordem do gabarito, nas saídas e no relatório |

PDF precisa do extra `pdf`. Um documento com várias páginas (PDF ou vários arquivos) vai numa
única chamada, uma imagem por página.

### `[gabarito]`

| Chave | Padrão | O que faz |
| --- | --- | --- |
| `arquivo` | `gabarito.jsonl` ou `gabarito.csv` | arquivo do gabarito, relativo à pasta |
| `nulos` | `["", "None", "null"]` | valores lidos como campo vazio (sem diferença de maiúsculas) |
| `ignorar` | `["(?)"]` | marcas de valor incerto: o campo sai da conta naquele documento, sem contar acerto nem erro |
| `tipo` | — | tipo de documento de todas as linhas, quando o gabarito não traz a coluna |
| `coluna_id` | `id` | CSV: coluna do id |
| `coluna_tipo` | — | CSV: coluna do tipo de documento |
| `coluna_arquivo` | — | CSV: coluna com o nome do arquivo, quando não é `docs/<id>.*` |
| `colunas` | — | CSV: `{ "Coluna no CSV" = "campo" }`, quando os nomes diferem |
| `separador` | `,` | CSV: separador |
| `encoding` | `utf-8-sig` | CSV: codificação |

### `[tipos.<tipo>.campos]`

Uma tabela por tipo de documento (`nfe`, `cnh`...). Cada campo é um nome de tipo
(`data_emissao = "data"`) ou uma tabela:

| Chave | O que faz |
| --- | --- |
| `tipo` | um dos [tipos de campo](#tipos-de-campo) ou `lista` |
| `descricao` | vai para o schema enviado ao modelo |
| `valores` | `enum`: valores permitidos, enviados no schema |
| `zero_e_vazio` | `true`: 0 e campo vazio valem o mesmo (ex.: desconto) |
| outras | parâmetros do comparador (`threshold`, `similaridade`, `sinonimos`, `sep`, `tol`) |

Um campo `lista` (itens de nota, por exemplo):

| Chave | Padrão | O que faz |
| --- | --- | --- |
| `subcampos` | obrigatório | `{ subcampo = "tipo" }` |
| `chaves` | todos os subcampos | subcampos usados para parear os itens do gabarito com os da saída |
| `texto` | — | subcampo de texto que desempata o pareamento |
| `limiar` | 0.6 | similaridade mínima do texto para formar um par |
| `obrigatorios` | todos os subcampos | subcampos que precisam estar certos para o item contar como correto |

O schema enviado ao modelo é gerado dessas tabelas: números viram `number`, `enum` lista os
valores, `lista` vira `array` de objetos, e todo campo aceita `null`.

## Gabarito

**JSONL**, um documento por linha:

```json
{"id": "nota-01", "tipo": "nfe", "gabarito": {"valor_total": "R$ 15,90", "itens": [{"descricao": "CAFE", "quantidade": 1, "valor_total": 15.9}]}}
{"id": "nota-02", "arquivos": ["docs/frente.jpg", "docs/verso.jpg"], "gabarito": {"valor_total": null}, "ignorar": ["itens"]}
```

| Chave | O que faz |
| --- | --- |
| `id` | identificador do documento; sem `arquivos`, o documento é `docs/<id>.*` |
| `tipo` | tipo de documento; opcional quando o `dataset.toml` tem um tipo só |
| `arquivos` (ou `arquivo`) | arquivos do documento, relativos à pasta, em ordem de página |
| `gabarito` | `{campo: valor}`; campo ausente ou `null` é campo vazio |
| `ignorar` | campos que não se avaliam neste documento |

**CSV**: uma coluna por campo, mais a coluna do id (e, se preciso, do tipo e do arquivo). Células
com várias linhas são aceitas. Campos `lista` só cabem em JSONL.

Os valores podem vir em qualquer formato que o comparador entenda: "R$ 1.234,56" ou 1234.56,
"02/11/2024" ou "2024-11-02", CPF com ou sem máscara.

## Tipos de campo

Cada campo termina em um desfecho: **correto**, **errado**, **omitido** (o gabarito tem valor e a
saída não) ou **inventado** (a saída tem valor e o gabarito não). Ambos vazios contam como correto.

| Tipo | Compara | Parâmetros | Diagnóstico |
| --- | --- | --- | --- |
| `cpf`, `cnpj`, `cpf_cnpj` | só os dígitos | — | `dv_invalido`, `so_formato` |
| `chave_nfe` | os 44 dígitos | — | `dv_invalido` |
| `nif` | NIF português, só os dígitos | — | `dv_invalido` |
| `data` | a data (AAAA-MM-DD, dd/mm/aaaa, dd/mm/aa, por extenso...) | — | `dia_mes_trocados`, `tipo_invalido` |
| `moeda` | o valor ("R$ 1.234,56" = 1234.56) | `tol` (padrão 0.01) | `tipo_invalido` |
| `quantidade` | o número ("1.000" = 1) | `tol` (padrão 0.001) | `tipo_invalido` |
| `inteiro` | os dígitos como número | — | `tipo_invalido` |
| `identificador` | letras e dígitos, sem pontuação | — | — |
| `texto` | sem acento, pontuação e caixa | `threshold` (padrão 1.0 = igual); `similaridade`: `sequencia` (padrão) ou `tokens` (palavras em qualquer ordem) | — |
| `enum` | o valor, sem acento, pontuação e caixa | `sinonimos = { "NF-e" = ["DANFE"] }` | — |
| `conjunto` | os itens, em qualquer ordem | `sep` (padrão `,` e `;`), `sinonimos` | `parcial` |

Além desses, o relatório marca `campo_trocado` (o valor é o de outro campo do mesmo documento),
`so_formato` (acerto que só difere na formatação) e `sem_resposta` (o documento falhou).

## Tipos próprios por plugin

Um arquivo listado em `plugins` registra o tipo com `register_kind`:

```python
from br_extract_eval.comparators import Kind, register_kind


def equals(gold, pred) -> bool:
    return normaliza(gold) == normaliza(pred)


def diagnose(gold, pred) -> str | None:  # opcional
    return None if valido(pred) else "tipo_invalido"


register_kind("placa", Kind(equals, diagnose))
```

Depois, `placa = "placa"` no `dataset.toml`. Exemplo completo:
[`examples/minimo/tipos.py`](https://github.com/MateusFreitas-C/br-extract-eval/blob/main/examples/minimo/tipos.py).

## Comandos

| Comando | O que faz |
| --- | --- |
| `br-extract-eval check PASTA` | confere o conjunto sem chamar modelo: arquivos que faltam, ids repetidos, marcadores e nulos por campo, páginas. Saída 0 (ok), 1 (problemas) ou 2 (`dataset.toml` inválido) |
| `br-extract-eval run --model M --dataset D` | roda o modelo e grava uma saída por documento em `outputs/<conjunto>/<modelo>/`, com latência, tokens e custo |
| `br-extract-eval report RUN_DIR` | gera `report.md` e `report.json` |
| `br-extract-eval rank R1 R2 ... --out DIR` | ranking dos modelos nos mesmos documentos |
| `br-extract-eval regress BASELINE ATUAL` | saída 0 (sem regressão), 1 (regressão) ou 2 (rodadas não comparáveis) |
| `br-extract-eval models` | lista os modelos do `models.toml` |

**`run`**

| Opção | O que faz |
| --- | --- |
| `--model` | nome do bloco no `models.toml` |
| `--dataset` | caminho de uma pasta com `dataset.toml`, ou `br-doc` |
| `--split` | split do br-doc (`test`, `valid`) |
| `--prompt` | arquivo com o prompt (precisa ter `{schema}`) |
| `--limit N` | só os N primeiros documentos |
| `--workers N` | chamadas em paralelo |
| `--out` | pasta base das saídas (padrão `outputs`) |
| `--retry-errors` | refaz só os documentos que falharam |
| `--force` | refaz todos |
| `--config` | outro `models.toml` |

Sem `--retry-errors` ou `--force`, `run` retoma de onde parou e pula o que já foi gravado.

**`report`**: `--out` grava em outra pasta. Para o br-doc, `--corrections` e `--no-corrections`
escolhem as correções do gabarito.

**`regress`**: `--max-drop` é a queda tolerada no acerto, em fração (padrão 0.02 = 2 p.p.). Um
escopo regride quando cai mais que isso **e** o IC 95% pareado da diferença fica abaixo de zero;
`--ignore-ci` usa só o limite. `regress` e `rank` recusam rodadas de conjuntos diferentes (o
sha256 do conjunto vai no manifesto de cada rodada) e avisam quando o prompt mudou.

## `models.toml`

Lido da pasta atual (ou de `--config`). As chaves de API vêm de variáveis de ambiente; um `.env`
na pasta atual (`HF_TOKEN=...`) é lido sem sobrescrever o ambiente.

| Chave | O que faz |
| --- | --- |
| `provider` | `huggingface`, `openai`, `gemini` ou `local` |
| `model` | nome do modelo no provedor |
| `api_key_env` | nome da variável com a chave (nunca a chave) |
| `base_url` | endereço do servidor (`local`) |
| `price_per_mtok` | `{ input = 0.25, output = 0.75 }`, US$ por milhão de tokens; sem ele, o custo fica vazio |
| `price_date` | quando o preço foi conferido; sai no relatório |
| `temperature` | padrão 0 |
| `max_tokens` | padrão 2048; notas com muitos itens precisam de mais |
| `response_format` | `none`, `json_object` ou `json_schema` (o suporte varia por provedor) |
| `hf_provider` | Hugging Face: roteamento (`auto`, `deepinfra`, `together`...); padrão `auto` |
| `hf_bill_to` | Hugging Face: organização que paga as chamadas |

Padrão de `response_format`: `none` no Hugging Face, `json_schema` na OpenAI e no Gemini,
`json_object` no `local`. A resposta é lida mesmo com cercas ```` ```json ````, texto em volta e
números com zero à esquerda.

Um provedor novo é uma classe com `@register("nome")` em `br_extract_eval.models` que implementa
`extract(images, schema, prompt)` e devolve `ExtractionResult`.
