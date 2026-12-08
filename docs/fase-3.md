# Fase 3 — runner, relatório por campo, custo e latência

**Data:** 03/12/2026
**Resultado:** o runner roda um modelo no dataset e o relatório sai por tipo de documento e por
campo canônico, com IC, erros de leitura separados dos de estrutura, custo e latência. Primeiro
relatório: Qwen3-VL-8B nos 81 documentos de teste do br-doc-extraction, **70% dos campos corretos
(IC 95% 66–74%)**, a US$ 0,27 por mil documentos e 3,6 s por documento. A revisão de 50 gabaritos
de CNH e RG achou 3,5% de campos errados no gabarito.

Relatório completo: [`results/br-doc-test/qwen-hf/report.md`](../results/br-doc-test/qwen-hf/report.md).

## O que entrou

| Módulo | O que faz |
| --- | --- |
| `runner` | `br-extract-eval run`: uma chamada por documento, grava saída, latência, tokens e custo em `outputs/<dataset>-<split>/<modelo>/`. Retoma de onde parou, `--retry-errors` refaz só as falhas. Erro de API (ex.: 429) é tentado de novo com espera crescente; resposta sem JSON não, porque é resultado do modelo. O manifesto `run.json` guarda modelo, preço e data do preço, sha256 do dataset e do prompt e os ids dos documentos, sem chave de API nem conta de cobrança |
| `report` | `br-extract-eval report`: relê o gabarito (confere o sha256 do dataset), aplica as correções, passa para campos canônicos e avalia. Grava `report.json` (agregados e desfechos por documento, nenhum valor) e `report.md` |
| `datasets.canonical` | Nome canônico e tipo brasileiro de cada campo. O teste tem 4 a 5 schemas por tipo, e o mesmo campo aparece com nomes diferentes (`nome`, `nome_completo`, `titular`; `company`, `empresa`). O modelo continua recebendo o schema original; o nome canônico só existe na avaliação. Todos os campos do teste e da validação caem na tabela, sem colisão |
| `datasets.corrections` | Correções do gabarito com o valor de antes: se o gabarito não tiver esse valor, o relatório para em vez de corrigir o documento errado |
| `stats` | Bootstrap por documento (1000 reamostragens, semente fixa, estratificado por tipo no total), só biblioteca padrão |
| `comparators.nif` | NIF português das faturas: 9 dígitos, prefixo PT opcional, DV módulo 11 |
| `models.toml` | Chave `price_date`: o custo sai com a data em que o preço foi conferido; sem preço, o relatório escreve "n/d" |

## Resultado: Qwen3-VL-8B no teste do br-doc

Rodada de 03/12/2026, 81 documentos (27 de cada tipo), uma chamada por vez, cobrança via Hugging
Face. Gabarito com as 13 correções da revisão.

| Tipo | Acerto | IC 95% | Docs 100% | Erros de leitura | Erros de estrutura | Sem correções |
| --- | --- | --- | --- | --- | --- | --- |
| CNH | 80% | 73–85% | 5 | 30 | 12 | 79% |
| RG | 70% | 62–77% | 4 | 45 | 16 | 66% |
| Fatura (PT) | 58% | 49–68% | 3 | 58 | 10 | 58% |
| **Total** | **70%** | 66–74% | 12 | 133 | 38 | 69% |

- **Erro de leitura:** o campo foi achado e lido errado (inclui DV inválido e dia e mês trocados).
  **Erro de estrutura:** omitido, inventado, valor do campo vizinho, tipo que não converte ou
  documento sem resposta. Outros 56 acertos só diferem do gabarito no formato.
- **Custo e latência:** p50 3,6 s, p95 5,5 s, máximo 6,9 s; 720 tokens de entrada e 125 de saída
  por documento; US$ 0,27 por mil documentos (US$ 0,02 na rodada), a US$ 0,25 / 0,75 por milhão
  de tokens, preço conferido em 03/12/2026. 4 documentos bateram no limite de requisições na
  primeira passada e passaram ao refazer: 0 falhas.

### O que a quebra por campo mostra

- **Campos curtos e delimitados vão bem:** CPF, registro geral, categoria, número de registro,
  data de nascimento e validade da CNH, total e imposto ficam entre 81% e 94%. Os erros que sobram são de dígito, e o DV mostra
  que são do modelo: 4 dos 4 CPFs errados na CNH e 3 dos 3 no RG têm DV inválido.
- **Uma letra errada em sobrenome raro:** no nome do RG (67%), 6 dos 9 erros têm similaridade de
  0,9 ou mais com o gabarito (ex.: uma consoante dobrada que vira simples). A comparação exata conta
  isso como erro, de propósito. Os nomes do dataset são fictícios e incomuns, o que provavelmente
  pesa contra um modelo que se apoia no idioma.
- **Invenção em foto cortada:** a data de emissão da CNH (53%) tem 7 campos inventados. Nas fotos
  que mostram só a metade de cima da CNH, a data não aparece e o gabarito está vazio; o modelo
  preenche com outra data do documento (conferido em dois casos: copiou a validade). É o modo de
  falha mais relevante para quem usa o modelo em produção.
- **NIF:** 7 dos 10 NIFs de emitente errados têm DV inválido: o modelo lê os dígitos mal.
- **Anotação ambígua, não erro do modelo:** três campos medem mais a convenção do dataset que o
  modelo, e devem ser lidos com essa ressalva:
  - `emissor` da fatura (33%): o gabarito traz a marca ("galp", "worten") e o modelo a razão
    social; dos 15 errados, 11 têm similaridade abaixo de 0,7.
  - `orgao_emissor` do RG (38%): o modelo copia as três linhas do cabeçalho da secretaria.
  - `doc_origem` do RG (33%): o dataset anota de três jeitos (só a linha C.NAS, só a cidade, os
    dois).
- **Número da fatura (50%):** mistura prefixo de série que um lado tem e o outro não (`FS `,
  `POST `) com dígitos perdidos de verdade.

## Revisão de 50 gabaritos (CNH e RG)

Amostra fixa de 25 CNH e 25 RG do teste (`scripts/fase3_revisao.py amostra`, semente 20261202).
Cada imagem foi comparada ao gabarito campo a campo; as divergências e as decisões estão em
[`data/corrections/revisao-br-doc.csv`](../data/corrections/revisao-br-doc.csv). Regra: só corrige
quando a imagem mostra o erro.

| Medida | Valor |
| --- | --- |
| Campos revisados | 375 (192 CNH, 183 RG) |
| Divergências apontadas | 16 |
| Aceitas | 13: 4 em CNH (2,1% dos campos), 9 em RG (4,9%) |
| **Campos errados no gabarito** | **3,5% (IC 95% 1,9–5,5%)** |
| Documentos com ao menos um erro | 11 de 50 |

- **Tipos de erro:** datas de expedição e nascimento trocadas (2 RGs), data de outro campo
  (validade com a 1ª habilitação), sobrenome da linha de continuação faltando (3), valor de outra
  linha (2 naturalidades e um registro geral com o código do rodapé), uma letra trocada e uma data de
  nascimento vazia que está visível.
- **Recusadas (3):** pai e mãe possivelmente trocados num documento que não rotula os dois (a linha
  marcada como mãe começa por um nome feminino, então o gabarito tem base) e um `doc_origem` cuja
  correção não resolveria a convenção inconsistente do campo.
- **Efeito no relatório:** +1 ponto no total e +4 no RG; nos campos de data e naturalidade do RG,
  cerca de 1 em cada 20 "erros" do modelo era erro do gabarito.
- **Um revisor só:** a revisão e as decisões foram feitas pelo Claude, conferindo cada imagem, sem
  segunda revisão humana. Nos casos duvidosos, as respostas do modelo já tinham sido vistas antes
  da decisão; a decisão se apoia na imagem, e o efeito é de um campo.
- As faturas não entraram na revisão.

## Decisões de método

- **Texto exato depois de normalizar** (sem acento, caixa e pontuação) em CNH e RG: uma letra
  trocada num nome é erro de leitura. Só o endereço da fatura usa similaridade de 0,85, porque o
  gabarito vem abreviado de jeitos diferentes ("av." e "avenida").
- **Identificadores exatos**, com o NIF validado pelo DV.
- **IC por bootstrap de documentos:** campos do mesmo documento são correlacionados (a mesma foto
  ruim afeta todos), então reamostrar campos estreitaria o IC sem motivo.
- **Gabarito relido na hora do relatório:** as correções entram sem rodar o modelo de novo.
- **Documento sem JSON válido** conta com todos os campos omitidos (`sem_resposta`), não sai da
  conta.

## Checagem contra as fases 1 e 2

O relatório novo, aplicado às saídas gravadas na fase 1 (20 documentos, gabarito original), dá
69% (CNH 80%, RG 63%, faturas 63%), contra 75% na fase 2. A diferença vem toda das regras mais
rígidas: com texto a 0,85 e o NIF como identificador, o relatório novo dá 107 de 144 contra 108
na fase 2, e o campo de diferença é um número de registro com um dígito faltando, que a fase 2
comparava como texto aproximado.

## Limitações

- **Amostra pequena por campo:** 27 documentos por tipo; vários campos têm IC de 40 pontos ou mais
  (filiação da mãe na CNH: 9–64%). O total tem margem de cerca de ±4 pontos. Comparar modelos pelo
  IC de cada um só distingue diferenças grandes; a fase 4 deve usar o bootstrap pareado da
  diferença nos mesmos documentos.
- **Provedor do preço:** o roteador do Hugging Face fica em `auto`, porque a versão instalada do
  `huggingface_hub` não aceita o Parasail pelo nome. Em 03/12/2026 o Parasail era o único provedor
  servindo o modelo, e o preço é o dele; se outro provedor entrar, o custo medido pode não bater.
- **Latência com uma chamada por vez** e sujeita ao limite de requisições do provedor; não mede
  vazão em paralelo.
- **Desvio do plano:** `scripts/semana1.py` mantém a própria regra de tipo dos campos em vez de usar
  a da biblioteca, para não mudar os números de reprodução da fase 1.

## Reproduzir

```bash
br-extract-eval run --model qwen-hf --dataset br-doc --split test
br-extract-eval report outputs/br-doc-test/qwen-hf --out results/br-doc-test/qwen-hf
br-extract-eval report outputs/br-doc-test/qwen-hf --no-corrections   # gabarito original
python scripts/fase3_revisao.py aplicar                               # taxa de erro do gabarito
```

## Próximo passo

Fase 4: ranking de 3–4 modelos no mesmo teste, com comparação pareada, e o modo de regressão
(`br-extract-eval regress`), usando `results/br-doc-test/qwen-hf/report.json` como primeiro
baseline.

Fase 5: carregador genérico de documentos (pasta ou JSONL com imagem, schema e gabarito por
documento) e prompt configurável na CLI, para avaliar conjuntos fora do br-doc sem escrever código.
A NF-e privada, com prompt, schema e itens próprios, entra no runner por ele, antes da versão
0.1.0 no PyPI.
