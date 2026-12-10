# Ranking em nfe-privada (todos)

- Documentos: 67, os mesmos para todos os modelos
- Gabarito: original, sem correções
- IC 95% por bootstrap de documentos (1000 reamostragens); diferenças com IC pareado (o mesmo documento dos dois lados)

## Geral

| # | Modelo | Acerto | IC 95% | Diferença para o 1º (IC 95%) | Erros de leitura | Erros de estrutura | Docs 100% | Latência p50 / p95 | US$ por mil docs | Medido em |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | qwen-hf-235b (`Qwen/Qwen3-VL-235B-A22B-Instruct`) | 84% | 81%–88% | — | 92 | 22 | 15 de 67 | 75,2 / 203,0 s | 1,55 | 2026-12-09 |
| 2 | qwen-hf (`Qwen/Qwen3-VL-8B-Instruct`) | 78% | 73%–82% | -6,6 p.p. (-9,6 p.p. a -3,5 p.p.) | 115 | 47 | 7 de 67 | 13,9 / 34,4 s | 1,55 | 2026-12-09 |
| 3 | gemma-hf (`google/gemma-4-31B-it`) | 61% | 56%–66% | -22,8 p.p. (-27,5 p.p. a -18,6 p.p.) | 221 | 59 | 0 de 67 | 16,9 / 46,5 s | 0,68 | 2026-12-09 |

Uma diferença para o 1º (qwen-hf-235b) com IC todo abaixo de zero é uma desvantagem real; se o IC cruza o zero, os dois empatam dentro do que esta amostra consegue separar.

## Por tipo de documento

| Tipo | qwen-hf-235b | qwen-hf | gemma-hf |
| --- | --- | --- | --- |
| nfe | **84% (81%–88%)** | 78% (73%–82%) | 61% (56%–66%) |

## nfe: por campo

| Campo | n | qwen-hf-235b | qwen-hf | gemma-hf | Melhor × pior |
| --- | --- | --- | --- | --- | --- |
| tipo_documento | 67 | **97%** | 96% | 94% | dentro do ruído |
| chave_acesso | 66 | **61%** | 48% | 2% | diferença real |
| data_emissao | 66 | 65% | **68%** | 56% | dentro do ruído |
| desconto | 66 | **98%** | 95% | 92% | diferença real |
| destinatario_documento | 66 | **79%** | 59% | 32% | diferença real |
| emitente_cnpj | 66 | **79%** | 77% | 32% | diferença real |
| emitente_razao_social | 66 | **83%** | 77% | 59% | diferença real |
| numero | 66 | **82%** | 71% | 56% | diferença real |
| serie | 66 | **94%** | 89% | 79% | diferença real |
| valor_produtos | 66 | **92%** | 86% | 85% | dentro do ruído |
| valor_total | 66 | **97%** | 86% | 89% | diferença real |

Melhor × pior: o IC 95% pareado da diferença entre o melhor e o pior modelo no campo. "Diferença real" quando o IC fica todo acima de zero.
