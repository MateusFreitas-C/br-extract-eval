# Fase 4 — ranking de modelos e modo de regressão

**Data:** 08/12/2026
**Resultado:** a biblioteca ganhou os dois comandos que fazem dela um pipeline de teste:
`regress`, que compara uma rodada nova com um baseline e falha no CI só quando um campo piora de
verdade, e `rank`, que compara modelos nos mesmos documentos. No teste do br-doc, o
**Gemma 4 31B acerta 86% dos campos**, 14 a 16 pontos à frente dos dois Qwen3-VL (72% e 70%), com
o menor custo dos três. O `regress` passou ao comparar o Qwen3-VL-8B com uma repetição dele mesmo,
e falhou com 16 regressões ao trocar o Gemma pelo Qwen3-VL-8B.

Ranking completo: [`results/br-doc-test/ranking.md`](../results/br-doc-test/ranking.md).

## O que entrou

| Módulo | O que faz |
| --- | --- |
| `stats.paired_bootstrap_diff` | IC 95% da diferença de acerto entre duas rodadas, reamostrando o **mesmo** documento dos dois lados. A dificuldade de cada documento se cancela, e o IC fica bem mais estreito que o de cada rodada isolada |
| `compare.check_comparable` | Recusa comparar rodadas com outro arquivo de dataset, outras correções do gabarito ou outros documentos. Prompt e versão da biblioteca diferentes viram aviso, não erro: mudar o prompt é justamente o que se quer testar |
| `br-extract-eval regress` | Diferença por campo, por tipo e no total, com IC pareado. Código de saída 0 (passou), 1 (regressão) ou 2 (rodadas não comparáveis); `--out` grava `regress.json` e `regress.md` |
| `br-extract-eval rank` | Ranking geral, por tipo e por campo, com custo, latência, a diferença de cada modelo para o primeiro e, em cada campo, se o melhor e o pior se separam de verdade |

### Regra do modo de regressão

Um escopo (o total, um tipo de documento ou um campo) **regride** quando:
1. o acerto cai mais que `--max-drop` (padrão 2 p.p.), **e**
2. o IC 95% pareado da diferença fica todo abaixo de zero.

A primeira condição ignora quedas pequenas demais para importar. A segunda ignora quedas que a
variação normal entre rodadas explica. `--ignore-ci` usa só o limite, para quem prefere um alarme
mais sensível e aceita falsos positivos.

## Resultado: três modelos abertos no teste do br-doc

81 documentos (27 CNH, 27 RG, 27 faturas portuguesas), mesmo prompt, gabarito com as 13 correções
da fase 3, todos pelo roteador do Hugging Face. Os dois modelos novos rodaram em 08/12/2026 pelo
provedor DeepInfra; o Qwen3-VL-8B é a rodada da fase 3 (03/12/2026, Parasail).

| # | Modelo | Acerto | IC 95% | Diferença para o 1º (IC pareado) | Docs 100% | Latência p50 / p95 | US$ por mil docs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Gemma 4 31B | **86%** | 83–89% | — | 35 de 81 | 4,8 / 10,1 s | 0,22 |
| 2 | Qwen3-VL-235B | 72% | 67–76% | −14,2 p.p. (−18,4 a −9,7) | 17 de 81 | 7,5 / 11,3 s | 0,26 |
| 3 | Qwen3-VL-8B | 70% | 66–74% | −15,9 p.p. (−20,1 a −11,8) | 12 de 81 | 3,6 / 5,5 s | 0,27 |

| Tipo | Gemma 4 31B | Qwen3-VL-235B | Qwen3-VL-8B |
| --- | --- | --- | --- |
| CNH | **93%** | 77% | 80% |
| RG | **84%** | 71% | 70% |
| Fatura (PT) | **79%** | 66% | 58% |

- **O Gemma lidera em todos os tipos** e em quase todos os campos. Em 14 campos a vantagem sobre o
  pior modelo é real no IC pareado. Os maiores saltos: NIF do emitente (73% contra 9% dos dois
  Qwen), data de emissão da CNH (84% contra 53%) e CPF do RG (96% contra 74–81%).
- **O Gemma inventa menos:** 8 campos inventados, contra 19 do Qwen3-VL-8B e 25 do 235B. Na data
  de emissão da CNH em fotos cortadas, o modo de falha que a fase 3 achou, foram 3 invenções contra
  7 de cada Qwen.
- **O tamanho quase não ajuda o Qwen:** o 235B fica 1,8 p.p. acima do 8B no total, dentro do ruído
  (IC pareado −2,0 a +5,5). Ele melhora de verdade só nas faturas (+8,0 p.p., IC +2,4 a +13,8). Os
  erros dele continuam sendo de leitura de dígito (CPF com um algarismo trocado, NIF errado) e,
  em 3 RGs sem CPF, ele preencheu o CPF com outro número do documento.
- **Custo não decide aqui:** os três ficam entre US$ 0,22 e 0,27 por mil documentos. O mais
  barato é também o mais preciso.
- **Os campos de anotação ambígua da fase 3** (emissor da fatura, órgão emissor e doc_origem do
  RG) continuam baixos para todos, entre 15% e 56%: o teto ali é a convenção do gabarito.

## O modo de regressão contra dados reais

| Comparação | O que simula | Resultado do `regress` |
| --- | --- | --- |
| Qwen3-VL-8B × repetição do Qwen3-VL-8B (temperatura 0, 08/12) | uma rodada nova sem nenhuma mudança | **passou** (código 0): total +0,4 p.p. (IC −0,5 a +1,4) |
| Gemma 4 31B → Qwen3-VL-8B | trocar o modelo por um pior | **falhou** (código 1): 16 regressões, incluindo o total e os três tipos |
| Qwen3-VL-8B → Qwen3-VL-235B | trocar por um modelo maior da mesma família | **passou**: total estável, fatura melhorou, nenhuma queda além do ruído |

- **Por que o IC pareado é necessário:** mesmo com temperatura 0, a repetição do Qwen3-VL-8B
  mudou o acerto em 6 campos (2 para baixo, 4 para cima). Com `--ignore-ci`, o `regress` teria
  falhado com 2 "regressões" (imposto da fatura −5,3 p.p., data de expedição do RG −3,7 p.p.) sem
  nada ter mudado. Com a regra padrão, as duas aparecem como "queda dentro do ruído".
- **Sensibilidade com esta amostra:** no total, o IC pareado da repetição tem cerca de ±1 p.p., e
  uma queda de 2 p.p. já seria apontada. Por campo, com 27 documentos, uma queda só é apontada
  quando pelo menos 4 documentos passam a errar sem nenhum passar a acertar (cerca de 15 p.p.).
  Para usar o `regress` como trava por campo, o conjunto precisa de mais documentos por tipo.

## Limitações

- **Amostra:** 27 documentos por tipo. O ranking geral é firme (as diferenças para o Gemma têm IC
  longe de zero), mas metade dos campos não separa os modelos.
- **Só modelos abertos, sem modelo local:** a máquina de desenvolvimento não tem GPU; o provedor
  `local` (Ollama, vLLM, LM Studio) existe e tem teste, mas não entrou no ranking. Nenhum modelo
  comercial entrou.
- **Provedores diferentes:** o Qwen3-VL-8B só tinha o Parasail; os outros dois rodaram no
  DeepInfra. Um provedor pode pré-processar a imagem de outro jeito; isso não foi testado.
- **Latência indicativa:** depende do provedor, do dia e da carga. A repetição do Qwen3-VL-8B
  (08/12, em paralelo com as outras rodadas) deu p50 de 3,9 s e p95 de 10,2 s, contra 3,6 s e
  5,5 s em 03/12.
- **Custo da fase:** cerca de US$ 0,06 nas três rodadas completas e nos testes rápidos.

## Reproduzir

```bash
br-extract-eval run --model gemma-hf --dataset br-doc --split test
br-extract-eval report outputs/br-doc-test/gemma-hf --out results/br-doc-test/gemma-hf
br-extract-eval rank results/br-doc-test/gemma-hf results/br-doc-test/qwen-hf-235b \
    results/br-doc-test/qwen-hf --out results/br-doc-test
br-extract-eval run --model qwen-hf --out outputs/repeticao          # teste de ruído
br-extract-eval report outputs/repeticao/br-doc-test/qwen-hf
br-extract-eval regress results/br-doc-test/qwen-hf outputs/repeticao/br-doc-test/qwen-hf
```

## Próximo passo

Fase 5: carregador genérico de documentos (pasta ou JSONL com imagem, schema e gabarito) e prompt
pela CLI, com a NF-e privada como primeiro conjunto fora do br-doc; depois a versão 0.1.0 no PyPI
e o post.
