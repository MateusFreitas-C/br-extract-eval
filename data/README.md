# Dados

Os dados não são versionados. Baixe para `data/raw/` (ignorado pelo git):

```bash
python -c "from huggingface_hub import hf_hub_download as d; [d('CLMARRARA/br-doc-extraction', f'data/{s}-00000-of-00001.parquet', repo_type='dataset', local_dir='data/raw/br-doc-extraction') for s in ('test', 'valid')]"
```

Colunas: `image` (bytes), `schema` (texto "### Esquema JSON: {...}"), `response` (gabarito JSON),
`type` (cnh, rg, invoice). Teste: 81 imagens; validação: 75; 27/25 por tipo.
As "notas fiscais" são faturas portuguesas (sem CNPJ, chave de NF-e ou itens).
Situação de licença: `docs/decisao-semana-1.md`.

## Correções do gabarito (versionadas)

`data/corrections/br-doc.json` traz as correções revisadas do gabarito do br-doc-extraction
(documento, campo, valor antigo, valor novo e motivo). `br-extract-eval report` as aplica por
padrão (`--no-corrections` usa o gabarito original). Cada correção confere o valor antigo: se o
gabarito baixado não tiver esse valor, o relatório para com erro em vez de corrigir o documento
errado. `revisao-br-doc.csv` é a planilha da revisão de 50 documentos (25 CNH e 25 RG do teste),
com a decisão de cada divergência; `scripts/fase3_revisao.py` sorteia a amostra e aplica as
aceitas. A revisão e as decisões foram feitas por um só revisor (o Claude, conferindo cada imagem),
sem segunda revisão humana: 13 das 16 divergências foram aceitas. Os dados de CNH e RG são fictícios segundo a fonte (BID Dataset).

Documentos privados (ex.: NF-e reais) ficam em `data/private/`, também ignorado pelo git;
publique só resultados agregados. Para avaliar um conjunto privado, monte nele uma pasta no formato
do carregador genérico (`dataset.toml`, gabarito e `docs/`, ver o README) e use
`ids_anonimos = true`: os ids das saídas e do relatório viram `doc-0001`, `doc-0002`..., sem nome
de arquivo. Tipos de campo e sinônimos que só fazem sentido para esse conjunto ficam num plugin
dentro da própria pasta. `scripts/nfe_para_pasta.py` monta assim a NF-e privada.

Fonte inicial: [CLMARRARA/br-doc-extraction](https://huggingface.co/datasets/CLMARRARA/br-doc-extraction):
510 imagens de CNH, RG e nota fiscal (170 de cada), com schema e JSON esperado.

Cuidados antes de usar ou publicar qualquer coisa:

1. **Licença e dados pessoais.** A página não declara licença, e os registros têm campos com
   aparência de dados pessoais. Conferir as licenças das fontes originais (BID Dataset e o conjunto
   de notas no Zenodo). Nenhuma imagem é publicada até isso estar resolvido em
   `docs/decisao-semana-1.md`.
2. **Cópias aumentadas.** As 1.218 linhas incluem augmentations; a avaliação usa só as imagens
   originais.
3. **Qualidade do gabarito.** As anotações foram geradas com LLM e revisadas à mão. A fase 3
   revisou uma amostra de 50 documentos; a taxa de erro está em `docs/fase-3.md`.
