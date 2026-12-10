# qwen-hf em nfe-privada (todos)

- Modelo: `Qwen/Qwen3-VL-8B-Instruct` via huggingface
- Documentos: 67 (67 com registro do runner)
- Gabarito: original, sem correções
- IC 95% por bootstrap de documentos (1000 reamostragens)

## Resumo

| Tipo | Docs | Campos | Acerto | IC 95% | Docs 100% | Erros de leitura | Erros de estrutura | Só formato |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nfe | 67 | 727 | 78% | 73%–82% | 7 | 115 | 47 | 32 |
| **Total** | 67 | 727 | 78% | 73%–82% | 7 | 115 | 47 | 32 |

Erro de leitura: o campo foi achado e lido errado (inclui DV inválido e dia e mês trocados). Erro de estrutura: omitido, inventado, valor do campo vizinho, tipo que não converte ou documento sem resposta. Só formato: acertos que diferem do gabarito só na formatação (máscara, data dd/mm/aaaa, caixa).

13 campos ficaram fora da conta porque o gabarito os marcou como incertos.

## Custo e latência

- Chamadas: 67, falhas: 1; medido em 2026-12-09
- Latência por documento: p50 13,9 s, p95 34,4 s, máx. 73,5 s
- Tokens médios por documento: 3540 de entrada, 883 de saída
- Custo: US$ 1,55 por mil documentos (US$ 0,1021 nesta rodada), com preço de US$ 0,25 / 0,75 por milhão de tokens de entrada / saída, conferido em 2026-12-03

## nfe

| Campo | Tipo | n | Acerto | IC 95% | Errado | Omitido | Inventado | Diagnósticos |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| tipo_documento | enum | 67 | 96% | 90%–100% | 2 | 1 | 0 | sem_resposta 1 |
| chave_acesso | chave_nfe | 66 | 48% | 36%–61% | 32 | 2 | 0 | dv_invalido 30, sem_resposta 1 |
| data_emissao | data | 66 | 68% | 58%–80% | 16 | 1 | 4 | dia_mes_trocados 13, sem_resposta 1 |
| desconto | moeda | 66 | 95% | 89%–100% | 0 | 2 | 1 | sem_resposta 1 |
| destinatario_documento | cpf_cnpj | 66 | 59% | 47%–71% | 13 | 13 | 1 | so_formato 6, dv_invalido 11, sem_resposta 1 |
| emitente_cnpj | cnpj | 66 | 77% | 67%–88% | 14 | 1 | 0 | so_formato 10, dv_invalido 10, sem_resposta 1 |
| emitente_razao_social | texto | 66 | 77% | 67%–86% | 13 | 1 | 1 | sem_resposta 1 |
| numero | inteiro | 66 | 71% | 59%–82% | 16 | 3 | 0 | so_formato 9, campo_trocado 6, sem_resposta 1 |
| serie | inteiro | 66 | 89% | 82%–97% | 5 | 2 | 0 | so_formato 7, campo_trocado 1, sem_resposta 1 |
| valor_produtos | moeda | 66 | 86% | 77%–94% | 4 | 1 | 4 | sem_resposta 1 |
| valor_total | moeda | 66 | 86% | 77%–94% | 7 | 1 | 1 | sem_resposta 1 |

### Lista `itens`

832 itens no gabarito, 756 na saída, 472 corretos (todos os subcampos obrigatórios certos): precisão 62%, revocação 57%, F1 59%. 87 itens omitidos e 11 inventados.

| Subcampo | Pares | Acerto |
| --- | --- | --- |
| descricao | 745 | 78% |
| quantidade | 745 | 71% |
| valor_unitario | 745 | 84% |
| valor_total | 745 | 82% |
