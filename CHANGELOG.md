# Changelog

## 0.1.0 — 2026-12

Primeira versão publicada.

- **Comparadores brasileiros:** CPF, CNPJ, chave de NF-e, NIF, datas, valores em reais,
  quantidades, identificadores, texto, enum e conjunto, com desfecho (correto, errado, omitido,
  inventado) e diagnóstico (`dv_invalido`, `dia_mes_trocados`, `so_formato`, `parcial`...).
- **Listas:** alinhamento determinístico de itens antes de pontuar, com precisão, revocação e F1.
- **Adaptador do ExtractBench:** métricas `br_*` e `br_lista`, coerção por campo.
- **Runner e relatório:** `run` grava saída, latência, tokens e custo por documento e retoma de
  onde parou; `report` mostra acerto por tipo e por campo com IC 95% por bootstrap, erros de
  leitura e de estrutura, custo por mil documentos e listas.
- **Comparação:** `regress` para CI (falha só quando a queda passa do limite e o IC pareado fica
  abaixo de zero) e `rank` para comparar modelos nos mesmos documentos.
- **Carregador genérico:** qualquer pasta com `dataset.toml`, gabarito JSONL ou CSV e documentos
  em imagem ou PDF; `check` confere o conjunto; marcadores de gabarito incerto; ids anônimos;
  tipos de campo próprios por plugin; `--prompt` na CLI.
- **Provedores:** Hugging Face Inference Providers, OpenAI e compatíveis (Ollama, vLLM, LM
  Studio) e Gemini, com várias páginas por chamada. A leitura da resposta tolera cercas
  ```json, texto em volta e números com zero à esquerda (`"serie": 001`).
- **Documentação:** README com início rápido e extras, e referência completa em
  `docs/referencia.md` (`dataset.toml`, gabarito, tipos de campo, comandos, `models.toml`).
