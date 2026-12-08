# gemma-hf em br-doc (test)

- Modelo: `google/gemma-4-31B-it` via huggingface
- Documentos: 81 (81 com registro do runner)
- Gabarito: com 13 correções revisadas
- IC 95% por bootstrap de documentos (1000 reamostragens)

## Resumo

| Tipo | Docs | Campos | Acerto | IC 95% | Docs 100% | Erros de leitura | Erros de estrutura | Só formato |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CNH | 27 | 209 | 93% | 89%–96% | 16 | 7 | 8 | 0 |
| Fatura (PT) | 27 | 162 | 79% | 72%–85% | 9 | 28 | 6 | 33 |
| RG | 27 | 200 | 84% | 79%–90% | 10 | 15 | 16 | 3 |
| **Total** | 81 | 571 | 86% | 83%–89% | 35 | 50 | 30 | 36 |

Erro de leitura: o campo foi achado e lido errado (inclui DV inválido e dia e mês trocados). Erro de estrutura: omitido, inventado, valor do campo vizinho, tipo que não converte ou documento sem resposta. Só formato: acertos que diferem do gabarito só na formatação (máscara, data dd/mm/aaaa, caixa).

## Custo e latência

- Chamadas: 81, falhas: 0; medido em 2026-12-08
- Latência por documento: p50 4,8 s, p95 10,1 s, máx. 23,7 s
- Tokens médios por documento: 813 de entrada, 140 de saída
- Custo: US$ 0,22 por mil documentos (US$ 0,0177 nesta rodada), com preço de US$ 0,20 / 0,40 por milhão de tokens de entrada / saída, conferido em 2026-12-08

## CNH

| Campo | Tipo | n | Acerto | IC 95% | Errado | Omitido | Inventado | Diagnósticos |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| categoria_habilitacao | enum | 27 | 100% | 100%–100% | 0 | 0 | 0 | - |
| cpf | cpf | 27 | 100% | 100%–100% | 0 | 0 | 0 | - |
| data_nascimento | data | 27 | 100% | 100%–100% | 0 | 0 | 0 | - |
| nome | texto | 27 | 93% | 81%–100% | 2 | 0 | 0 | - |
| data_emissao | data | 19 | 84% | 68%–100% | 0 | 0 | 3 | - |
| num_registro | identificador | 19 | 100% | 100%–100% | 0 | 0 | 0 | - |
| data_validade | data | 16 | 100% | 100%–100% | 0 | 0 | 0 | - |
| data_1a_habilitacao | data | 14 | 100% | 100%–100% | 0 | 0 | 0 | - |
| filiacao_mae | texto | 11 | 45% | 18%–73% | 6 | 0 | 0 | campo_trocado 2 |
| doc_identidade | identificador | 8 | 100% | 100%–100% | 0 | 0 | 0 | - |
| local_emissao | texto | 8 | 75% | 38%–100% | 0 | 0 | 2 | - |
| filiacao_pai | texto | 6 | 67% | 33%–100% | 2 | 0 | 0 | campo_trocado 1 |

## Fatura (PT)

| Campo | Tipo | n | Acerto | IC 95% | Errado | Omitido | Inventado | Diagnósticos |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| data_emissao | data | 27 | 96% | 89%–100% | 1 | 0 | 0 | so_formato 4 |
| emissor | texto | 27 | 52% | 33%–70% | 13 | 0 | 0 | so_formato 13 |
| total | moeda | 27 | 100% | 100%–100% | 0 | 0 | 0 | - |
| numero | identificador | 22 | 64% | 45%–82% | 8 | 0 | 0 | so_formato 1 |
| imposto | moeda | 19 | 89% | 74%–100% | 2 | 0 | 0 | - |
| endereco | texto | 18 | 83% | 67%–100% | 1 | 0 | 2 | so_formato 15 |
| nif_comprador | nif | 11 | 64% | 36%–91% | 0 | 4 | 0 | - |
| nif_emitente | nif | 11 | 73% | 45%–100% | 3 | 0 | 0 | dv_invalido 1 |

## RG

| Campo | Tipo | n | Acerto | IC 95% | Errado | Omitido | Inventado | Diagnósticos |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| cpf | cpf | 27 | 96% | 89%–100% | 1 | 0 | 0 | dv_invalido 1 |
| data_expedicao | data | 27 | 96% | 89%–100% | 1 | 0 | 0 | - |
| nome | texto | 27 | 93% | 81%–100% | 2 | 0 | 0 | campo_trocado 1 |
| registro_geral | identificador | 27 | 100% | 100%–100% | 0 | 0 | 0 | - |
| naturalidade | texto | 23 | 96% | 87%–100% | 1 | 0 | 0 | so_formato 2 |
| data_nascimento | data | 21 | 90% | 76%–100% | 1 | 1 | 0 | - |
| filiacao_mae | texto | 13 | 54% | 23%–85% | 6 | 0 | 0 | campo_trocado 6 |
| filiacao_pai | texto | 13 | 46% | 15%–69% | 7 | 0 | 0 | campo_trocado 7 |
| orgao_emissor | texto | 13 | 46% | 23%–77% | 6 | 0 | 1 | - |
| doc_origem | texto | 9 | 56% | 22%–89% | 4 | 0 | 0 | so_formato 1 |
