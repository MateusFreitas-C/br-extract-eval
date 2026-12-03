# qwen-hf em br-doc (test)

- Modelo: `Qwen/Qwen3-VL-8B-Instruct` via huggingface
- Documentos: 81 (81 com registro do runner)
- Gabarito: com 13 correções revisadas
- IC 95% por bootstrap de documentos (1000 reamostragens)

## Resumo

| Tipo | Docs | Campos | Acerto | IC 95% | Docs 100% | Erros de leitura | Erros de estrutura | Só formato |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CNH | 27 | 209 | 80% | 73%–85% | 5 | 30 | 12 | 26 |
| Fatura (PT) | 27 | 162 | 58% | 49%–68% | 3 | 58 | 10 | 21 |
| RG | 27 | 200 | 70% | 62%–77% | 4 | 45 | 16 | 9 |
| **Total** | 81 | 571 | 70% | 66%–74% | 12 | 133 | 38 | 56 |

Erro de leitura: o campo foi achado e lido errado (inclui DV inválido e dia e mês trocados). Erro de estrutura: omitido, inventado, valor do campo vizinho, tipo que não converte ou documento sem resposta. Só formato: acertos que diferem do gabarito só na formatação (máscara, data dd/mm/aaaa, caixa).

## Custo e latência

- Chamadas: 81, falhas: 0; medido em 2026-12-03
- Latência por documento: p50 3,6 s, p95 5,5 s, máx. 6,9 s
- Tokens médios por documento: 720 de entrada, 125 de saída
- Custo: US$ 0,27 por mil documentos (US$ 0,0222 nesta rodada), com preço de US$ 0,25 / 0,75 por milhão de tokens de entrada / saída, conferido em 2026-12-03

## CNH

| Campo | Tipo | n | Acerto | IC 95% | Errado | Omitido | Inventado | Diagnósticos |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| categoria_habilitacao | enum | 27 | 85% | 70%–96% | 4 | 0 | 0 | - |
| cpf | cpf | 27 | 85% | 70%–96% | 4 | 0 | 0 | dv_invalido 4 |
| data_nascimento | data | 27 | 93% | 81%–100% | 2 | 0 | 0 | so_formato 9 |
| nome | texto | 27 | 81% | 67%–96% | 5 | 0 | 0 | - |
| data_emissao | data | 19 | 53% | 32%–74% | 2 | 0 | 7 | so_formato 6 |
| num_registro | identificador | 19 | 89% | 74%–100% | 2 | 0 | 0 | - |
| data_validade | data | 16 | 94% | 81%–100% | 1 | 0 | 0 | so_formato 4, campo_trocado 1 |
| data_1a_habilitacao | data | 14 | 86% | 64%–100% | 2 | 0 | 0 | so_formato 5, campo_trocado 1 |
| filiacao_mae | texto | 11 | 36% | 9%–64% | 7 | 0 | 0 | - |
| doc_identidade | identificador | 8 | 88% | 62%–100% | 1 | 0 | 0 | - |
| local_emissao | texto | 8 | 62% | 25%–100% | 0 | 0 | 3 | so_formato 2 |
| filiacao_pai | texto | 6 | 67% | 33%–100% | 2 | 0 | 0 | - |

## Fatura (PT)

| Campo | Tipo | n | Acerto | IC 95% | Errado | Omitido | Inventado | Diagnósticos |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| data_emissao | data | 27 | 81% | 67%–96% | 5 | 0 | 0 | so_formato 2, dia_mes_trocados 1 |
| emissor | texto | 27 | 33% | 19%–52% | 15 | 2 | 1 | so_formato 9 |
| total | moeda | 27 | 85% | 70%–96% | 4 | 0 | 0 | - |
| numero | identificador | 22 | 50% | 32%–68% | 11 | 0 | 0 | so_formato 1 |
| imposto | moeda | 19 | 84% | 68%–100% | 3 | 0 | 0 | - |
| endereco | texto | 18 | 44% | 22%–67% | 8 | 0 | 2 | so_formato 8 |
| nif_comprador | nif | 11 | 36% | 9%–64% | 4 | 2 | 1 | campo_trocado 1, dv_invalido 2 |
| nif_emitente | nif | 11 | 9% | 0%–27% | 10 | 0 | 0 | so_formato 1, campo_trocado 1, dv_invalido 7 |

## RG

| Campo | Tipo | n | Acerto | IC 95% | Errado | Omitido | Inventado | Diagnósticos |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| cpf | cpf | 27 | 81% | 67%–96% | 3 | 1 | 1 | dv_invalido 3 |
| data_expedicao | data | 27 | 74% | 59%–89% | 7 | 0 | 0 | so_formato 4, campo_trocado 1, tipo_invalido 2 |
| nome | texto | 27 | 67% | 48%–85% | 9 | 0 | 0 | - |
| registro_geral | identificador | 27 | 85% | 70%–96% | 4 | 0 | 0 | - |
| naturalidade | texto | 23 | 78% | 61%–96% | 5 | 0 | 0 | so_formato 3 |
| data_nascimento | data | 21 | 76% | 57%–95% | 4 | 1 | 0 | so_formato 2, dia_mes_trocados 1, tipo_invalido 1 |
| filiacao_mae | texto | 13 | 54% | 31%–77% | 5 | 1 | 0 | campo_trocado 1 |
| filiacao_pai | texto | 13 | 54% | 23%–85% | 6 | 0 | 0 | campo_trocado 1 |
| orgao_emissor | texto | 13 | 38% | 15%–69% | 4 | 0 | 4 | - |
| doc_origem | texto | 9 | 33% | 11%–67% | 4 | 2 | 0 | - |
