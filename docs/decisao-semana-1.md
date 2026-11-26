# Nota de decisão — semana 1

**Data:** 26/11/2026
**Decisão:** estender o ExtractBench, sem escrever um núcleo próprio. A rodada com um modelo real
(Qwen3-VL-8B) confirmou os buracos que a sonda apontou.

## Resumo

O ExtractBench ([código](https://github.com/ContextualAI/extract-bench), MIT, `pip install extract-bench`)
já resolve o esqueleto: schema com métrica por campo, registro de métricas extensível e relatório em
JSON, CSV e Markdown. Ele falha justamente no recorte brasileiro. Numa sonda com saídas **corretas**
que só mudam o formato, ele aprova 77% dos campos (92 de 120), e 3 das 6 notas nem chegam a ser
avaliadas. Esse buraco é o produto deste projeto.

## O que foi testado

Amostra fixa de 20 documentos do split de teste (7 CNH, 7 RG, 6 notas; semente 20261126), só com
métricas determinísticas do ExtractBench: `string_exact` em datas, enums e identificadores,
`string_fuzzy` (0,85) em nomes e `number_tolerance` (0,01) em valores. Reproduzível com
`python scripts/semana1.py probe`.

**Sonda:** o gabarito com cerca de metade dos campos de texto reformatados de um jeito que um humano
aceitaria (CPF sem máscara, data em dd/mm/aaaa, mudança de caixa).

| Tipo de falha | Campos | Exemplo (gabarito → saída) |
| --- | --- | --- |
| Máscara em CPF/RG | 14 | `327.774.544-93` → `32777454493` |
| Formato de data | 13 | `2008-11-17` → `17/11/2008` |
| Caixa em enum | 1 | `AB` → `Ab` |
| Documento abortado | 3 docs | `total` do gabarito vem como `"35,00"` (texto) |

Com normalização brasileira, a mesma sonda chegaria a 100%.

### Rodada real: Qwen3-VL-8B-Instruct

Hugging Face Inference Providers, 26/11/2026, mesma amostra de 20 documentos, mesmas métricas.
Reproduzível com `python scripts/semana1.py predict --model qwen-hf` e depois `evaluate`.

| Medida | Valor |
| --- | --- |
| Documentos avaliados | 13 de 20 (7 descartados pelo ExtractBench) |
| Campos aprovados | 72 de 96 (75%) |
| Falhas só de formato (data em dd/mm/aaaa) | 8 |
| Erros reais | 16 |
| Aprovação com normalização brasileira | 83% |
| Latência por documento | p50 2,4 s, máx. 3,6 s |

- **Dos 7 documentos descartados,** 4 são notas com o `total` do gabarito em texto, e 3 são RG ou CNH
  em que o modelo devolveu `null` num campo de texto. Para o ExtractBench, um `null` num campo
  `"type": "string"` é erro de tipo e derruba o documento inteiro.
- **O modelo ignora o formato pedido:** o prompt pede AAAA-MM-DD, e o Qwen devolve datas em
  dd/mm/aaaa. Sem normalização, essas datas contam como erro, embora a leitura esteja certa.
- **Os erros reais misturam leitura e estrutura:** `A/31036` → `A/1036` e `AB` → `A5` são erros de
  leitura; já trocar data de nascimento por data de expedição é erro de estrutura. Isso confirma a
  regra do plano de reportar os dois tipos em separado.
- **O gabarito também tem falhas:** há `local_emissao` vazio (`""`) num documento em que o campo está
  visível. Isso reforça a revisão manual de 50 gabaritos.

### Limitações do ExtractBench encontradas

1. **Sem normalização de documentos brasileiros.** As opções são exata, sem caixa, fuzzy ou LLM-juiz.
   Um fuzzy aceitaria `327.774.544-93` contra `327.774.544-98`, um dígito verificador errado.
2. **Aborta o documento inteiro** quando um valor não bate com o tipo do schema (`ValueError` em
   `schema_value_instantiator`). Um modelo que devolve `"5,72"` num campo numérico, ou `null` num campo
   de texto, perde o documento todo em vez de perder só aquele campo. Na rodada real, isso descartou
   35% da amostra.
3. **Listas só por LLM.** `array_llm` manda as duas listas para um LLM (padrão: Gemini 2.5 Flash via
   LiteLLM), que devolve as contagens. Não existe alinhamento determinístico, o que é ruim para CI.
4. **Nulos ficam ambíguos.** Com tipo `["string","null"]`, o campo ganha um ramo `anyOf` com a métrica
   padrão `string_semantic` (LLM). Omitido e inventado aparecem só no `reason` do detalhe, sem
   contagem própria.

### Ponto de extensão

`global_metric_registry.register_metric(...)` aceita métricas novas (classe com `metric_id` e
`async evaluate(node, config)`). Comparadores de CPF, CNPJ, data, moeda e chave de NF-e entram como
métricas do ExtractBench. As limitações 2 e 3 pedem uma camada em volta: coerção e validação por campo
antes da chamada, mais uma métrica de alinhamento determinístico de listas.

## NF-e brasileiras (conjunto privado)

O dataset público não tem NF-e, então montamos um conjunto privado com 62 arquivos de notas reais
(DANFE de NF-e e cupons NFC-e, 2024–2025). As imagens e os gabaritos ficam só localmente, em
`data/private/`, fora do git; aqui entram apenas números agregados.

**Como o gabarito foi feito:**
1. Um modelo grande (Qwen3-VL-235B) pré-anotou 84 páginas.
2. A chave de acesso foi lida do código de barras do DANFE e do QR code da NFC-e (43 páginas). Da
   chave saem o CNPJ do emitente, o número, a série e o modelo, sem depender de modelo nenhum.
3. Revisão campo a campo contra a imagem em 300 dpi, com conferência de dígitos verificadores e das
   contas (quantidade × unitário, soma dos itens, total). Cerca de 570 correções na pré-anotação.
4. Resultado: 67 páginas válidas (37 NF-e, 29 NFC-e, 1 continuação) e 832 itens avaliáveis;
   18 páginas excluídas (NFS-e, cupons não fiscais, notas manuais, repetidas) e 1 dividida em duas.
   Restam 17 dúvidas de leitura em 9 páginas, quase todas em descrições de itens desbotadas.

**Rodada com Qwen3-VL-8B-Instruct** (26/11/2026, mesmas 67 páginas, p50 9,3 s por página; 2 páginas
sem JSON válido):

| Campo | Comparador brasileiro | String exata |
| --- | --- | --- |
| Chave de acesso | 48% | 48% |
| Número da nota | 82% | 38% |
| CNPJ do emitente | 77% | 59% |
| Documento do destinatário | 59% | 45% |
| Data de emissão | 64% | 64% |
| Valor total | 86% | 86% |
| Cabeçalho, todos os campos | 79% | 69% |
| Quantidade do item | 75% | 41% |

Itens inteiros corretos (quantidade, unitário e total): precisão 66%, revocação 60%, F1 63%.

**O que isso mostra:**
- **Validadores pegam a maioria dos erros sem gabarito.** Das 34 chaves erradas, 30 têm dígito
  verificador inválido e 2 vieram vazias; só 2 passariam por uma chave real. Dos 15 CNPJs errados,
  10 falham no DV. Um avaliador fuzzy aceitaria quase todas.
- **Datas:** 16 dos 18 erros de data são dia e mês trocados (`2024-02-11` em vez de `2024-11-02`). É
  erro real de leitura, não de formato, e precisa aparecer separado no relatório.
- **Formato inflaria os erros:** sem normalização, número, série, CNPJ e quantidade perdem de 14 a
  44 pontos percentuais só por zeros à esquerda, máscara ou `1.000` vs `1`.
- **Modelo grande não resolve:** o Qwen 235B acertou a chave em 44% das páginas com código de barras;
  o 8B, em 48% do conjunto. Ler 44 dígitos seguidos é o ponto fraco dos dois.

## Licença dos dados

| Fonte | Licença | Observação |
| --- | --- | --- |
| [CLMARRARA/br-doc-extraction](https://huggingface.co/datasets/CLMARRARA/br-doc-extraction) | não declarada | Cópia de [tech4humans/br-doc-extraction](https://huggingface.co/datasets/tech4humans/br-doc-extraction), também sem licença |
| [BID Dataset](https://github.com/ricardobnjunior/Brazilian-Identity-Document-Dataset) (CNH, RG) | não declarada | O [artigo](https://sol.sbc.org.br/index.php/sibgrapi_estendido/article/view/12997) afirma que todos os dados são fictícios; o README pede citação |
| [Cruz & Castelli 2022](https://zenodo.org/records/6371710) (notas) | CC BY 4.0 | São faturas **portuguesas** de uma empresa privada |

**Conclusão:** usar localmente para avaliar, sem redistribuir imagens. O repositório publica só o
script que baixa da fonte, os gabaritos derivados quando a licença permitir, e resultados agregados,
sempre com as citações. CNH e RG têm dados fictícios segundo a fonte, então o risco de dado pessoal é
baixo nesses dois tipos.

## Achados sobre o dataset que mudam o plano

- **Não há NF-e brasileira.** As 170 "notas fiscais" são faturas de Portugal (Galp, Pingo Doce, NIF
  com prefixo `PT`), sem CNPJ, chave de acesso ou lista de itens. Do escopo, o comparador de chave de
  NF-e e o alinhamento de itens ficam **sem dados para testar**.
- **O schema varia por documento.** No teste há 4 a 5 schemas distintos por tipo e 12 a 14 nomes de
  campo (`nome_completo`, `titular`; `company`, `empresa`). O ranking por campo precisa de um
  mapeamento para campos canônicos.
- **O gabarito tem tipos inconsistentes.** O `total` vem como texto com vírgula em 8 de 27 notas do
  teste e em 8 de 25 da validação.
- **O split de teste tem 81 imagens** (27 por tipo) e a validação, 75. O conjunto de avaliação é de
  156 documentos originais.

## Decisão e motivo

Estender o ExtractBench. Ele é MIT, já está no PyPI, tem registro de métricas e relatório prontos, e
um paper que dá credibilidade. Reescrever isso tomaria a semana 2 inteira sem diferencial. O valor
deste projeto está no que falta a ele: comparadores brasileiros, coerção por campo, alinhamento
determinístico de listas e campos canônicos.

A dependência fica isolada num adaptador: se a API do ExtractBench mudar ou travar algo, troca-se o
núcleo sem mexer nos comparadores.

## Consequência para as semanas 2–5

- **Semana 2:** comparadores como métricas do ExtractBench, mais a camada de coerção e o
  alinhamento determinístico de listas.
- **Semana 3:** o runner normaliza os schemas do dataset para campos canônicos antes de avaliar.
- **NF-e:** conjunto privado de 67 páginas com gabarito revisado; publica-se só o agregado. O
  alinhamento guloso de itens de `scripts/nfe_avaliar.py` é o ponto de partida da métrica de listas.

## Fechamento da semana 1 (26/11/2026)

- [x] Rodada real com Qwen3-VL-8B (cobrança na organização do HF, opção `hf_bill_to`).
- [x] Fonte de NF-e: notas reais privadas, avaliadas localmente (seção acima).
- [x] Dúvidas do gabarito de NF-e: as 17 restantes foram **aceitas como estão**. São quase todas
  letras incertas em descrições de itens desbotados, em páginas cujos valores fecham nas contas.
  Ficam registradas em `data/private/nfe/duvidas.md` e afetam no máximo o acerto de `descricao`.
- [ ] Revisão de 50 gabaritos do br-doc-extraction (CNH e RG): **adiada para a semana 3**, junto com
  o mapeamento para campos canônicos. Até lá, os números nesse dataset valem como indicativos.
