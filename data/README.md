# Dados

Os dados não são versionados. Baixe para `data/raw/` (ignorado pelo git):

```bash
python -c "from huggingface_hub import hf_hub_download as d; [d('CLMARRARA/br-doc-extraction', f'data/{s}-00000-of-00001.parquet', repo_type='dataset', local_dir='data/raw/br-doc-extraction') for s in ('test', 'valid')]"
```

Colunas: `image` (bytes), `schema` (texto "### Esquema JSON: {...}"), `response` (gabarito JSON),
`type` (cnh, rg, invoice). Teste: 81 imagens; validação: 75; 27/25 por tipo.
As "notas fiscais" são faturas portuguesas (sem CNPJ, chave de NF-e ou itens).
Situação de licença: `docs/decisao-semana-1.md`.

Documentos privados (ex.: NF-e reais) ficam em `data/private/`, também ignorado pelo git;
publique só resultados agregados.

Fonte inicial: [CLMARRARA/br-doc-extraction](https://huggingface.co/datasets/CLMARRARA/br-doc-extraction):
510 imagens de CNH, RG e nota fiscal (170 de cada), com schema e JSON esperado.

Cuidados antes de usar ou publicar qualquer coisa:

1. **Licença e dados pessoais.** A página não declara licença, e os registros têm campos com
   aparência de dados pessoais. Conferir as licenças das fontes originais (BID Dataset e o conjunto
   de notas no Zenodo). Nenhuma imagem é publicada até isso estar resolvido em
   `docs/decisao-semana-1.md`.
2. **Cópias aumentadas.** As 1.218 linhas incluem augmentations; a avaliação usa só as imagens
   originais.
3. **Qualidade do gabarito.** As anotações foram geradas com LLM e revisadas à mão. Revisar uma
   amostra de 50 documentos e reportar a taxa de erro do gabarito.
