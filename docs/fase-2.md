# Fase 2 — comparadores brasileiros e alinhamento de listas

**Data:** 02/12/2026
**Resultado:** a avaliação deixou de abortar documentos e passou a separar erro de leitura de erro
de estrutura. Nas mesmas saídas do Qwen3-VL-8B da fase 1, os 20 documentos agora são avaliados
(antes eram 13). Nos 13 que o ExtractBench já avaliava, a aprovação é de 83%, exatamente o que a
nota da fase 1 estimava para a normalização brasileira.

## O que entrou

| Módulo | O que faz |
| --- | --- |
| `comparators` | `compare(tipo, gabarito, saída)` devolve o desfecho do campo (correto, errado, omitido, inventado) e um diagnóstico. Tipos: `cpf`, `cnpj`, `cpf_cnpj`, `chave_nfe`, `data`, `moeda`, `quantidade`, `inteiro`, `identificador`, `texto`, `enum`. `register_kind` aceita tipos novos |
| `comparators.data` | Lê AAAA-MM-DD, dd/mm/aaaa, dd/mm/aa, ddmmaaaa e datas por extenso; detecta dia e mês trocados |
| `comparators.moeda` | Lê "R$ 1.234,56" como Decimal; "1.000" vale 1000 em valores e 1 em quantidades |
| `align` | Alinhamento determinístico de itens (sem LLM): pares, omitidos, inventados, precisão, revocação e F1 |
| `coerce` | Converte cada valor ao tipo do schema antes do ExtractBench; o que não converte vira erro do campo, não do documento |
| `extractbench` | Registra as métricas `br_*` e `br_lista` no ExtractBench; `evaluate()` junta coerção, avaliação e diagnóstico `campo_trocado` |

Diagnósticos que o relatório já pode separar: `so_formato` (passou graças à normalização),
`dv_invalido` (dígito verificador errado: erro de leitura detectável sem gabarito),
`dia_mes_trocados`, `tipo_invalido` e `campo_trocado` (valor de outro campo do mesmo tipo: erro de
estrutura).

## Checagem contra a fase 1

Mesmas saídas gravadas, sem chamar modelo. Reproduzível com
`python scripts/semana1.py evaluate --model qwen-hf --br`, `python scripts/semana1.py probe --br` e
`python scripts/nfe_avaliar.py evaluate --model qwen-hf`.

| Medida | Fase 1 | Fase 2 |
| --- | --- | --- |
| br-doc: documentos avaliados | 13 de 20 | 20 de 20 |
| br-doc: aprovação nos 13 documentos de antes | 75% (83% estimado com normalização) | 83% (80 de 96) |
| br-doc: aprovação nos 20 documentos | — | 75% (108 de 144) |
| Sonda (saídas corretas, formato trocado) | 77%, 3 documentos abortados | 99% (142 de 144), nenhum abortado |
| NF-e: cabeçalho, comparador BR | 79% | 79% (idêntico campo a campo) |
| NF-e: itens corretos | 502 de 832, F1 63% | 502 de 832, F1 63% |

- **Por tipo, br-doc:** CNH 84% (46 de 55), RG 75% (38 de 51), notas 63% (24 de 38).
- **Erros do Qwen no br-doc:** 25 errados, 6 omitidos e 5 inventados. Desses, 4 são campos
  trocados (data de nascimento no lugar da expedição e vice-versa) e 3 são CPFs com DV inválido.
  Os `"null"` escritos como texto agora contam como omissão.
- **Diagnóstico nas NF-e:** das 34 chaves erradas, 30 têm DV inválido e 2 vieram vazias. Dos 18
  erros de data, 16 são dia e mês trocados. Dos 15 CNPJs errados, 10 têm DV inválido. Os números
  batem com a nota da fase 1, agora calculados pela biblioteca.
- **Sonda em 99%, não 100%:** nos 2 campos restantes, a perturbação da fase 1 apagou as letras da
  série do número da fatura (`FTR 2/68637` → `268637`). Isso perde informação, e o comparador de
  identificador exige as letras de propósito.
- **Uma diferença nas NF-e:** a coluna de string exata de `valor_unitario` foi de 86% para 85%. O
  alinhamento novo desempata itens repetidos pela posição (`|i − j|`); o antigo, pelo maior índice.
  Em notas com itens iguais, isso muda qual par é comparado, mas não a contagem pelo comparador
  brasileiro.

## Limitações

- O desempate por posição é guloso: com um item a mais no início da saída, itens idênticos podem ser
  pareados cruzados. Para itens iguais a contagem não muda; um alinhamento ótimo que preserve a ordem
  fica para depois, se aparecer caso real.
- `campo_trocado` só olha campos do primeiro nível do documento.
- Depois da coerção, `so_formato` não aparece em campos numéricos (`"35,00"` e `35` viram o mesmo
  número antes da métrica).
- A matriz do CI (Python 3.11 e 3.13) não foi rodada localmente; aqui só há 3.14.

## Próximo passo

Fase 3: o runner (schema, gabarito e saídas → relatório por campo com custo e latência), o
mapeamento para campos canônicos e a revisão de 50 gabaritos de CNH e RG.
