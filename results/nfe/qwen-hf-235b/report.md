# qwen-hf-235b em nfe-privada (todos)

- Modelo: `Qwen/Qwen3-VL-235B-A22B-Instruct` via huggingface
- Documentos: 67 (67 com registro do runner)
- Gabarito: original, sem correções
- IC 95% por bootstrap de documentos (1000 reamostragens)

## Resumo

| Tipo | Docs | Campos | Acerto | IC 95% | Docs 100% | Erros de leitura | Erros de estrutura | Só formato |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nfe | 67 | 727 | 84% | 81%–88% | 15 | 92 | 22 | 0 |
| **Total** | 67 | 727 | 84% | 81%–88% | 15 | 92 | 22 | 0 |

Erro de leitura: o campo foi achado e lido errado (inclui DV inválido e dia e mês trocados). Erro de estrutura: omitido, inventado, valor do campo vizinho, tipo que não converte ou documento sem resposta. Só formato: acertos que diferem do gabarito só na formatação (máscara, data dd/mm/aaaa, caixa).

13 campos ficaram fora da conta porque o gabarito os marcou como incertos.

## Custo e latência

- Chamadas: 67, falhas: 0; medido em 2026-12-09
- Latência por documento: p50 75,2 s, p95 203,0 s, máx. 302,3 s
- Tokens médios por documento: 3542 de entrada, 961 de saída
- Custo: US$ 1,55 por mil documentos (US$ 0,1041 nesta rodada), com preço de US$ 0,20 / 0,88 por milhão de tokens de entrada / saída, conferido em 2026-12-08

## nfe

| Campo | Tipo | n | Acerto | IC 95% | Errado | Omitido | Inventado | Diagnósticos |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| tipo_documento | enum | 67 | 97% | 93%–100% | 2 | 0 | 0 | - |
| chave_acesso | chave_nfe | 66 | 61% | 47%–71% | 26 | 0 | 0 | dv_invalido 25 |
| data_emissao | data | 66 | 65% | 53%–76% | 19 | 0 | 4 | dia_mes_trocados 17 |
| desconto | moeda | 66 | 98% | 95%–100% | 0 | 0 | 1 | - |
| destinatario_documento | cpf_cnpj | 66 | 79% | 68%–88% | 8 | 3 | 3 | dv_invalido 8 |
| emitente_cnpj | cnpj | 66 | 79% | 68%–88% | 14 | 0 | 0 | dv_invalido 12 |
| emitente_razao_social | texto | 66 | 83% | 74%–92% | 10 | 0 | 1 | - |
| numero | inteiro | 66 | 82% | 73%–91% | 12 | 0 | 0 | campo_trocado 2 |
| serie | inteiro | 66 | 94% | 88%–98% | 4 | 0 | 0 | campo_trocado 1 |
| valor_produtos | moeda | 66 | 92% | 85%–98% | 0 | 0 | 5 | - |
| valor_total | moeda | 66 | 97% | 92%–100% | 0 | 0 | 2 | - |

### Lista `itens`

832 itens no gabarito, 837 na saída, 740 corretos (todos os subcampos obrigatórios certos): precisão 88%, revocação 89%, F1 89%. 20 itens omitidos e 25 inventados.

| Subcampo | Pares | Acerto |
| --- | --- | --- |
| descricao | 812 | 72% |
| quantidade | 812 | 95% |
| valor_unitario | 812 | 94% |
| valor_total | 812 | 93% |
