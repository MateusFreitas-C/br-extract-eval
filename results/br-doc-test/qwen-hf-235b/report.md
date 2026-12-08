# qwen-hf-235b em br-doc (test)

- Modelo: `Qwen/Qwen3-VL-235B-A22B-Instruct` via huggingface
- Documentos: 81 (81 com registro do runner)
- Gabarito: com 13 correções revisadas
- IC 95% por bootstrap de documentos (1000 reamostragens)

## Resumo

| Tipo | Docs | Campos | Acerto | IC 95% | Docs 100% | Erros de leitura | Erros de estrutura | Só formato |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CNH | 27 | 209 | 77% | 70%–84% | 7 | 35 | 13 | 5 |
| Fatura (PT) | 27 | 162 | 66% | 57%–76% | 7 | 47 | 8 | 28 |
| RG | 27 | 200 | 71% | 63%–79% | 3 | 38 | 20 | 10 |
| **Total** | 81 | 571 | 72% | 67%–76% | 17 | 120 | 41 | 43 |

Erro de leitura: o campo foi achado e lido errado (inclui DV inválido e dia e mês trocados). Erro de estrutura: omitido, inventado, valor do campo vizinho, tipo que não converte ou documento sem resposta. Só formato: acertos que diferem do gabarito só na formatação (máscara, data dd/mm/aaaa, caixa).

## Custo e latência

- Chamadas: 81, falhas: 0; medido em 2026-12-08
- Latência por documento: p50 7,5 s, p95 11,3 s, máx. 13,3 s
- Tokens médios por documento: 720 de entrada, 127 de saída
- Custo: US$ 0,26 por mil documentos (US$ 0,0207 nesta rodada), com preço de US$ 0,20 / 0,88 por milhão de tokens de entrada / saída, conferido em 2026-12-08

## CNH

| Campo | Tipo | n | Acerto | IC 95% | Errado | Omitido | Inventado | Diagnósticos |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| categoria_habilitacao | enum | 27 | 89% | 74%–100% | 3 | 0 | 0 | - |
| cpf | cpf | 27 | 89% | 78%–100% | 3 | 0 | 0 | dv_invalido 3 |
| data_nascimento | data | 27 | 89% | 78%–100% | 3 | 0 | 0 | so_formato 1, campo_trocado 1 |
| nome | texto | 27 | 81% | 67%–96% | 5 | 0 | 0 | - |
| data_emissao | data | 19 | 53% | 32%–74% | 2 | 0 | 7 | so_formato 1 |
| num_registro | identificador | 19 | 89% | 74%–100% | 2 | 0 | 0 | - |
| data_validade | data | 16 | 75% | 56%–94% | 4 | 0 | 0 | - |
| data_1a_habilitacao | data | 14 | 100% | 100%–100% | 0 | 0 | 0 | so_formato 1 |
| filiacao_mae | texto | 11 | 18% | 0%–45% | 9 | 0 | 0 | campo_trocado 1 |
| doc_identidade | identificador | 8 | 75% | 38%–100% | 2 | 0 | 0 | - |
| local_emissao | texto | 8 | 50% | 12%–88% | 1 | 0 | 3 | so_formato 2 |
| filiacao_pai | texto | 6 | 33% | 0%–67% | 4 | 0 | 0 | campo_trocado 1 |

## Fatura (PT)

| Campo | Tipo | n | Acerto | IC 95% | Errado | Omitido | Inventado | Diagnósticos |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| data_emissao | data | 27 | 78% | 63%–93% | 5 | 0 | 1 | so_formato 2, dia_mes_trocados 2 |
| emissor | texto | 27 | 52% | 33%–70% | 12 | 0 | 1 | so_formato 12 |
| total | moeda | 27 | 85% | 70%–96% | 4 | 0 | 0 | - |
| numero | identificador | 22 | 64% | 45%–82% | 8 | 0 | 0 | so_formato 1 |
| imposto | moeda | 19 | 74% | 53%–89% | 5 | 0 | 0 | - |
| endereco | texto | 18 | 72% | 50%–89% | 3 | 0 | 2 | so_formato 13 |
| nif_comprador | nif | 11 | 64% | 36%–91% | 2 | 1 | 1 | dv_invalido 2 |
| nif_emitente | nif | 11 | 9% | 0%–27% | 10 | 0 | 0 | campo_trocado 2, dv_invalido 7 |

## RG

| Campo | Tipo | n | Acerto | IC 95% | Errado | Omitido | Inventado | Diagnósticos |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| cpf | cpf | 27 | 74% | 56%–89% | 4 | 0 | 3 | dv_invalido 4 |
| data_expedicao | data | 27 | 74% | 59%–89% | 7 | 0 | 0 | so_formato 1, campo_trocado 1 |
| nome | texto | 27 | 85% | 70%–96% | 4 | 0 | 0 | - |
| registro_geral | identificador | 27 | 93% | 81%–100% | 2 | 0 | 0 | - |
| naturalidade | texto | 23 | 74% | 57%–91% | 6 | 0 | 0 | so_formato 4 |
| data_nascimento | data | 21 | 81% | 62%–95% | 4 | 0 | 0 | so_formato 1, campo_trocado 1 |
| filiacao_mae | texto | 13 | 38% | 15%–69% | 8 | 0 | 0 | campo_trocado 4 |
| filiacao_pai | texto | 13 | 62% | 31%–85% | 5 | 0 | 0 | campo_trocado 4 |
| orgao_emissor | texto | 13 | 15% | 0%–38% | 4 | 0 | 7 | so_formato 2 |
| doc_origem | texto | 9 | 56% | 22%–89% | 4 | 0 | 0 | so_formato 2 |
