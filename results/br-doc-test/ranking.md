# Ranking em br-doc (test)

- Documentos: 81, os mesmos para todos os modelos
- Gabarito: com 13 correções revisadas
- IC 95% por bootstrap de documentos (1000 reamostragens); diferenças com IC pareado (o mesmo documento dos dois lados)

## Geral

| # | Modelo | Acerto | IC 95% | Diferença para o 1º (IC 95%) | Erros de leitura | Erros de estrutura | Docs 100% | Latência p50 / p95 | US$ por mil docs | Medido em |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | gemma-hf (`google/gemma-4-31B-it`) | 86% | 83%–89% | — | 50 | 30 | 35 de 81 | 4,8 / 10,1 s | 0,22 | 2026-12-08 |
| 2 | qwen-hf-235b (`Qwen/Qwen3-VL-235B-A22B-Instruct`) | 72% | 67%–76% | -14,2 p.p. (-18,4 p.p. a -9,7 p.p.) | 120 | 41 | 17 de 81 | 7,5 / 11,3 s | 0,26 | 2026-12-08 |
| 3 | qwen-hf (`Qwen/Qwen3-VL-8B-Instruct`) | 70% | 66%–74% | -15,9 p.p. (-20,1 p.p. a -11,8 p.p.) | 133 | 38 | 12 de 81 | 3,6 / 5,5 s | 0,27 | 2026-12-03 |

Uma diferença para o 1º (gemma-hf) com IC todo abaixo de zero é uma desvantagem real; se o IC cruza o zero, os dois empatam dentro do que esta amostra consegue separar.

## Por tipo de documento

| Tipo | gemma-hf | qwen-hf-235b | qwen-hf |
| --- | --- | --- | --- |
| CNH | **93% (89%–96%)** | 77% (70%–84%) | 80% (73%–85%) |
| Fatura (PT) | **79% (72%–85%)** | 66% (57%–76%) | 58% (49%–68%) |
| RG | **84% (79%–90%)** | 71% (63%–79%) | 70% (62%–77%) |

## CNH: por campo

| Campo | n | gemma-hf | qwen-hf-235b | qwen-hf | Melhor × pior |
| --- | --- | --- | --- | --- | --- |
| categoria_habilitacao | 27 | **100%** | 89% | 85% | diferença real |
| cpf | 27 | **100%** | 89% | 85% | diferença real |
| data_nascimento | 27 | **100%** | 89% | 93% | dentro do ruído |
| nome | 27 | **93%** | 81% | 81% | dentro do ruído |
| data_emissao | 19 | **84%** | 53% | 53% | diferença real |
| num_registro | 19 | **100%** | 89% | 89% | dentro do ruído |
| data_validade | 16 | **100%** | 75% | 94% | diferença real |
| data_1a_habilitacao | 14 | **100%** | **100%** | 86% | dentro do ruído |
| filiacao_mae | 11 | **45%** | 18% | 36% | dentro do ruído |
| doc_identidade | 8 | **100%** | 75% | 88% | dentro do ruído |
| local_emissao | 8 | **75%** | 50% | 62% | dentro do ruído |
| filiacao_pai | 6 | **67%** | 33% | **67%** | dentro do ruído |

## Fatura (PT): por campo

| Campo | n | gemma-hf | qwen-hf-235b | qwen-hf | Melhor × pior |
| --- | --- | --- | --- | --- | --- |
| data_emissao | 27 | **96%** | 78% | 81% | diferença real |
| emissor | 27 | **52%** | **52%** | 33% | dentro do ruído |
| total | 27 | **100%** | 85% | 85% | diferença real |
| numero | 22 | **64%** | **64%** | 50% | dentro do ruído |
| imposto | 19 | **89%** | 74% | 84% | dentro do ruído |
| endereco | 18 | **83%** | 72% | 44% | diferença real |
| nif_comprador | 11 | **64%** | **64%** | 36% | diferença real |
| nif_emitente | 11 | **73%** | 9% | 9% | diferença real |

## RG: por campo

| Campo | n | gemma-hf | qwen-hf-235b | qwen-hf | Melhor × pior |
| --- | --- | --- | --- | --- | --- |
| cpf | 27 | **96%** | 74% | 81% | diferença real |
| data_expedicao | 27 | **96%** | 74% | 74% | diferença real |
| nome | 27 | **93%** | 85% | 67% | diferença real |
| registro_geral | 27 | **100%** | 93% | 85% | diferença real |
| naturalidade | 23 | **96%** | 74% | 78% | diferença real |
| data_nascimento | 21 | **90%** | 81% | 76% | dentro do ruído |
| filiacao_mae | 13 | **54%** | 38% | **54%** | dentro do ruído |
| filiacao_pai | 13 | 46% | **62%** | 54% | dentro do ruído |
| orgao_emissor | 13 | **46%** | 15% | 38% | dentro do ruído |
| doc_origem | 9 | **56%** | **56%** | 33% | dentro do ruído |

Melhor × pior: o IC 95% pareado da diferença entre o melhor e o pior modelo no campo. "Diferença real" quando o IC fica todo acima de zero.
