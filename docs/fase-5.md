# Fase 5 — carregador genérico, PDF com várias páginas e versão 0.1.0

**Data:** 09/12/2026
**Resultado:** a biblioteca passou a avaliar qualquer conjunto de documentos só com arquivos: uma
pasta com os documentos (imagem ou PDF), um gabarito e um `dataset.toml` dizendo o tipo de cada
campo. O primeiro conjunto fora do br-doc foi a NF-e privada da fase 1, agora pelo runner. Nela, o
**Qwen3-VL-235B acerta 84% dos campos do cabeçalho e 89% de F1 nos itens**. O Gemma 4 31B, que
liderava o br-doc com folga, cai para último com 61%. Num conjunto, o melhor modelo foi o pior no
outro: é para medir isso nos seus próprios documentos que a biblioteca existe.

Ranking completo: [`results/nfe/ranking.md`](../results/nfe/ranking.md).

## O que entrou

| Módulo | O que faz |
| --- | --- |
| `datasets.pasta` | Lê uma pasta com `dataset.toml`, gabarito (JSONL ou CSV) e `docs/`. Gera o schema enviado ao modelo a partir dos tipos de campo, aceita listas com subcampos, marcadores de gabarito incerto (`(?)` por padrão: o campo sai da conta naquele documento) e nulos, ids anônimos (`doc-0001`…) e plugins com tipos de campo próprios |
| `datasets.pdf` | PDF vira uma imagem JPEG por página (`pypdfium2`), com `dpi`, `max_paginas` e `lado_max` configuráveis; imagens grandes são reduzidas |
| `Document.pages` | Um documento tem uma ou mais páginas. Os três provedores mandam uma parte de imagem por página na mesma chamada. `Document.image` continua devolvendo a primeira |
| `comparators` | `texto` com `similaridade = "tokens"` (palavras em qualquer ordem), `enum` com `sinonimos` ("DANFE" igual a "NF-e") e o tipo novo `conjunto` (vários itens separados por vírgula, com diagnóstico `parcial` quando só parte bate) |
| `br-extract-eval check PASTA` | Confere o conjunto sem chamar modelo: arquivos que faltam, ids repetidos, marcadores e nulos por campo, tipo de cada campo e total de páginas. Não imprime valores |
| `run --dataset PASTA --prompt arquivo.txt` | O runner aceita uma pasta no lugar do br-doc. O prompt vem da CLI, depois do `dataset.toml`, depois do padrão (que não mudou, para o baseline do br-doc manter o hash) |
| `report` | Campos marcados como incertos ficam fora do n e aparecem contados. Seção nova de listas: precisão, revocação e F1 de itens, omitidos, inventados e acerto por subcampo. Páginas por documento e documentos cortados por `max_paginas` |
| `models._common.parse_json` | Aceita números com zero à esquerda (`"serie": 001`), que viram texto. Sem isso, o Qwen3-VL-8B perdia 13 das 67 notas inteiras |
| Empacotamento | Versão 0.1.0, extra `pdf`, `CHANGELOG.md` e workflow de publicação no PyPI por trusted publishing na tag `v*` |

A identidade de um conjunto em pasta é o sha256 do `dataset.toml`, do gabarito, dos plugins e de
cada documento. Ela vai para o mesmo campo do manifesto que o br-doc usa, então `regress` e `rank`
recusam comparar rodadas de conjuntos diferentes sem nenhuma mudança.

O exemplo sintético [`examples/minimo/`](../examples/minimo/) tem três cupons de combustível (PNG,
JPEG e um PDF de 2 páginas), lista de itens, campo de conjunto, enum com sinônimos, um tipo
próprio por plugin (placa Mercosul) e um campo marcado como incerto. Ele roda nos testes e serve
de modelo para montar um conjunto.

## Conferência do carregador

O mesmo conjunto da fase 1 (67 páginas de NF-e e NFC-e, 727 campos de cabeçalho, 832 itens) foi
convertido para o formato de pasta por `scripts/nfe_para_pasta.py`, com o gabarito revisado e
`ids_anonimos = true`.

- **Sem chamar modelo:** as saídas gravadas do Qwen3-VL-8B na fase 2, avaliadas pelo carregador
  novo, dão os mesmos números da fase 2, campo a campo: cabeçalho 79%, 502 de 832 itens, F1 63%.
- **Rodada nova do Qwen3-VL-8B (09/12):** cabeçalho 78% (IC 73–82%), dentro do ruído dos 79% da
  fase 2. Nos itens, F1 59%. A diferença vem quase toda de uma nota de 76 itens cuja resposta não
  virou JSON em nenhuma das tentativas. Sem ela, a revocação de itens fica em 62%, perto dos 60% da
  fase 2.

## Resultado: três modelos abertos na NF-e

67 páginas, mesmo prompt da fase 1, todos pelo roteador do Hugging Face em 09/12/2026 (Qwen3-VL-8B
no Parasail, os outros dois no DeepInfra).

| # | Modelo | Cabeçalho | IC 95% | Diferença para o 1º (IC pareado) | Itens: F1 | Itens inventados | US$ por mil páginas |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Qwen3-VL-235B | **84%** | 81–88% | — | **89%** | 25 | 1,55 |
| 2 | Qwen3-VL-8B | 78% | 73–82% | −6,6 p.p. (−9,6 a −3,5) | 59% | 11 | 1,55 |
| 3 | Gemma 4 31B | 61% | 56–66% | −22,8 p.p. (−27,5 a −18,6) | 58% | 152 | 0,68 |

- **Na NF-e, o tamanho ajuda o Qwen:** o 235B fica 6,6 p.p. acima do 8B no cabeçalho, com IC
  pareado longe de zero, e acerta 740 itens contra 472. No br-doc, a diferença entre os dois
  estava dentro do ruído. As notas têm muito mais texto miúdo por página, e é aí que o modelo
  maior se separa: chave de acesso (61% contra 48%), documento do destinatário (79% contra 59%) e
  número da nota (82% contra 71%).
- **O Gemma lê mal números longos nestas páginas:** acerta 2% das chaves de acesso e 32% dos
  CNPJs, contra 61% e 79% do 235B. Das 60 chaves que ele devolveu, só 8 têm os 44 dígitos; as
  outras vão de 15 a 58. O erro é perder ou inventar trechos, não trocar um dígito. Nos itens, 26% das descrições batem, e 152 itens são inventados.
- **Uma pista para o Gemma:** ele gasta cerca de 1,3 mil tokens de entrada por página, contra 3,5
  mil dos dois Qwen, com o mesmo prompt e a mesma imagem. Ele recebe a página com bem menos tokens
  de imagem, o que basta para um RG ou uma CNH, mas não para uma nota com dezenas de linhas de itens.
  A hipótese não foi testada aqui (recortar a página ou pedir mais tokens de imagem ao provedor).
- **Data de emissão é o campo mais fraco dos três** (56–68%), e a maior parte dos erros do 235B
  é dia e mês trocados (17 de 19), o mesmo modo de falha que a fase 2 achou no 8B.
- **Custo:** os dois Qwen ficam em US$ 1,55 por mil páginas, cerca de seis vezes o br-doc, porque
  cada página de nota rende 3,5 mil tokens de imagem e perto de mil de saída. O Gemma é o mais
  barato porque recebe menos tokens de imagem.

## Limitações

- **Uma rodada por modelo, 67 páginas.** O ranking geral é firme (as diferenças para o 235B têm IC
  longe de zero), mas três campos não separam os modelos.
- **`rank` e `regress` ainda não olham listas.** Os números de itens acima vêm de cada `report`.
- **Latência não comparável nesta rodada:** os três modelos rodaram ao mesmo tempo, e o Parasail
  devolveu 429 (limite de requisições) para todas as páginas do Qwen3-VL-8B na primeira tentativa.
  As páginas foram refeitas com `--retry-errors`, um modelo por vez. O p50 de 75 s do 235B reflete
  a fila do provedor naquele momento, não o modelo.
- **Falhas contam como erro:** uma página (a nota de 76 itens) falhou no Qwen3-VL-8B e no Gemma
  nas duas tentativas. O Gemma repetiu a mesma linha até o limite de 6 mil tokens de saída; o
  Qwen devolveu JSON inválido. Ela entra no relatório com todos os campos como "sem resposta".
- **PDF com várias páginas:** testado com o exemplo sintético e nos testes; a NF-e tem uma página
  por documento. O custo e o limite de páginas por chamada variam por provedor.
- **CSV não aceita listas:** gabarito com itens precisa ser JSONL.
- **Custo da fase:** cerca de US$ 0,30 nas três rodadas, nas repetições e nos testes rápidos.

## Reproduzir

```bash
pip install "br-extract-eval[hf,pdf,extractbench]"
br-extract-eval check examples/minimo
br-extract-eval run --model gemma-hf --dataset examples/minimo
br-extract-eval report outputs/exemplo-minimo/gemma-hf

# NF-e (as páginas e o gabarito são privados, só os agregados estão no repositório)
python scripts/nfe_para_pasta.py
br-extract-eval check data/private/nfe/conjunto
br-extract-eval run --model qwen-hf-235b --dataset data/private/nfe/conjunto --workers 1
br-extract-eval report outputs/nfe-privada/qwen-hf-235b --out results/nfe/qwen-hf-235b
br-extract-eval rank results/nfe/qwen-hf-235b results/nfe/qwen-hf results/nfe/gemma-hf \
    --out results/nfe
```

## Próximo passo

Publicar a 0.1.0 no PyPI (tag `v0.1.0`, depois de cadastrar o trusted publisher) e o post. Depois:
listas no `regress` e no `rank`, um teste de resolução de imagem para o Gemma e um modelo local.
