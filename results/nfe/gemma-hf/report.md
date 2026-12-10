# gemma-hf em nfe-privada (todos)

- Modelo: `google/gemma-4-31B-it` via huggingface
- Documentos: 67 (67 com registro do runner)
- Gabarito: original, sem correções
- IC 95% por bootstrap de documentos (1000 reamostragens)

## Resumo

| Tipo | Docs | Campos | Acerto | IC 95% | Docs 100% | Erros de leitura | Erros de estrutura | Só formato |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nfe | 67 | 727 | 61% | 56%–66% | 0 | 221 | 59 | 2 |
| **Total** | 67 | 727 | 61% | 56%–66% | 0 | 221 | 59 | 2 |

Erro de leitura: o campo foi achado e lido errado (inclui DV inválido e dia e mês trocados). Erro de estrutura: omitido, inventado, valor do campo vizinho, tipo que não converte ou documento sem resposta. Só formato: acertos que diferem do gabarito só na formatação (máscara, data dd/mm/aaaa, caixa).

13 campos ficaram fora da conta porque o gabarito os marcou como incertos.

## Custo e latência

- Chamadas: 67, falhas: 1; medido em 2026-12-09
- Latência por documento: p50 16,9 s, p95 46,5 s, máx. 60,1 s
- Tokens médios por documento: 1344 de entrada, 1027 de saída
- Custo: US$ 0,68 por mil documentos (US$ 0,0449 nesta rodada), com preço de US$ 0,20 / 0,40 por milhão de tokens de entrada / saída, conferido em 2026-12-08

## nfe

| Campo | Tipo | n | Acerto | IC 95% | Errado | Omitido | Inventado | Diagnósticos |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| tipo_documento | enum | 67 | 94% | 88%–99% | 3 | 1 | 0 | sem_resposta 1 |
| chave_acesso | chave_nfe | 66 | 2% | 0%–5% | 59 | 6 | 0 | dv_invalido 58, sem_resposta 1 |
| data_emissao | data | 66 | 56% | 44%–68% | 24 | 1 | 4 | dia_mes_trocados 5, sem_resposta 1 |
| desconto | moeda | 66 | 92% | 85%–98% | 1 | 3 | 1 | sem_resposta 1 |
| destinatario_documento | cpf_cnpj | 66 | 32% | 20%–44% | 26 | 18 | 1 | dv_invalido 26, sem_resposta 1 |
| emitente_cnpj | cnpj | 66 | 32% | 21%–44% | 40 | 5 | 0 | dv_invalido 39, sem_resposta 1 |
| emitente_razao_social | texto | 66 | 59% | 48%–71% | 26 | 1 | 0 | so_formato 2, sem_resposta 1 |
| numero | inteiro | 66 | 56% | 44%–68% | 26 | 3 | 0 | campo_trocado 3, sem_resposta 1 |
| serie | inteiro | 66 | 79% | 70%–88% | 11 | 3 | 0 | sem_resposta 1 |
| valor_produtos | moeda | 66 | 85% | 74%–92% | 4 | 5 | 1 | campo_trocado 1, sem_resposta 1 |
| valor_total | moeda | 66 | 89% | 80%–97% | 5 | 2 | 0 | sem_resposta 1 |

### Lista `itens`

832 itens no gabarito, 807 na saída, 475 corretos (todos os subcampos obrigatórios certos): precisão 59%, revocação 57%, F1 58%. 177 itens omitidos e 152 inventados.

| Subcampo | Pares | Acerto |
| --- | --- | --- |
| descricao | 655 | 26% |
| quantidade | 655 | 81% |
| valor_unitario | 655 | 77% |
| valor_total | 655 | 83% |
