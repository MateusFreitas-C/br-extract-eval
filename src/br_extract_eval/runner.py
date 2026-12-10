"""Runner: roda um modelo nos documentos e grava saída, custo e latência de cada um.

O runner não avalia nada e não grava o gabarito: o relatório (`report.py`) relê o dataset e aplica
as correções do gabarito. Assim, corrigir o gabarito não exige chamar o modelo de novo.

Estrutura de `out_dir`:
    run.json        manifesto: modelo, preço e data, dataset, hash do prompt, início e fim
    <doc_id>.json   um registro por documento, com `output` ou `error` e o número de páginas
                    enviadas (`pages`; `pages_total` quando `max_paginas` cortou o documento)
"""

from __future__ import annotations

import hashlib
import json
import platform
import threading
import time
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .datasets import DatasetSpec, Document
from .models import ExtractionModel
from .models._common import ParseError
from .models.prompt import DEFAULT_PROMPT, build_prompt

MANIFEST = "run.json"
# Opções do models.toml que não vão para o manifesto: identificam conta, não o experimento.
_PRIVATE_OPTIONS = {"hf_bill_to"}


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def doc_path(out_dir: Path, doc_id: str) -> Path:
    return out_dir / f"{doc_id}.json"


def model_info(model: ExtractionModel) -> dict[str, Any]:
    """O que identifica o modelo no manifesto, sem chave de API nem conta de cobrança."""
    info: dict[str, Any] = {"name": model.name}
    config = getattr(model, "config", None)
    if config is not None:
        info |= {
            "provider": config.provider,
            "model": config.model,
            "base_url": config.base_url,
            "options": {k: v for k, v in config.options.items() if k not in _PRIVATE_OPTIONS},
            "price_per_mtok": (
                {"input": config.price.input, "output": config.price.output}
                if config.price
                else None
            ),
            "price_date": config.price.date if config.price else None,
        }
    return info


def _record(
    doc: Document, model: ExtractionModel, prompt: str, retries: int, backoff_s: float
) -> dict[str, Any]:
    """Chama o modelo. Erro de API (429, timeout) é tentado de novo com espera crescente;
    resposta sem JSON não é, porque é resultado do modelo, não falha de transporte."""
    rec: dict[str, Any] = {"id": doc.id, "type": doc.doc_type, "started_at": _now()}
    try:
        pages = doc.pages
    except Exception as e:  # arquivo ilegível: registra como erro do documento, sem chamar
        return rec | {"output": None, "error": f"{type(e).__name__}: {e}"[:500], "attempts": 0}
    rec["pages"] = len(pages)
    if pages.truncated:
        rec["pages_total"] = pages.total
    for attempt in range(1, retries + 2):
        try:
            r = model.extract(list(pages), doc.schema, prompt)
            break
        except ParseError as e:
            return rec | {"output": None, "error": f"ParseError: {e}"[:500], "attempts": attempt}
        except Exception as e:  # falha do modelo também é resultado: registra e segue
            if attempt > retries:
                return rec | {
                    "output": None,
                    "error": f"{type(e).__name__}: {e}"[:500],
                    "attempts": attempt,
                }
            time.sleep(backoff_s * 2 ** (attempt - 1))
    rec["attempts"] = attempt
    return rec | {
        "output": r.output,
        "latency_s": r.latency_s,
        "input_tokens": r.input_tokens,
        "output_tokens": r.output_tokens,
        "cost_usd": r.cost_usd,
    }


def _pending(docs: list[Document], out_dir: Path, force: bool, retry_errors: bool):
    for doc in docs:
        path = doc_path(out_dir, doc.id)
        if force or not path.exists():
            yield doc
        elif retry_errors and json.loads(path.read_text(encoding="utf-8")).get("error"):
            yield doc


def run(
    model: ExtractionModel,
    docs: Iterable[Document],
    out_dir: Path,
    *,
    dataset: DatasetSpec | None = None,
    prompt_template: str = DEFAULT_PROMPT,
    workers: int = 1,
    force: bool = False,
    retry_errors: bool = False,
    retries: int = 2,
    backoff_s: float = 5.0,
    on_done: Callable[[dict[str, Any]], None] | None = None,
) -> Path:
    """Roda `model` em cada documento ainda sem registro em `out_dir` e atualiza o manifesto.

    Retoma de onde parou: documentos já gravados são pulados. `retry_errors` refaz só os que
    falharam; `force` refaz todos. Cada chamada que falha na API é repetida até `retries` vezes,
    com espera de `backoff_s`, depois o dobro, e assim por diante. Devolve `out_dir`.
    """
    from . import __version__

    docs = list(docs)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / MANIFEST
    previous = (
        json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    )
    prompt_hash = hashlib.sha256(prompt_template.encode()).hexdigest()
    if previous and previous.get("prompt_sha256") != prompt_hash and not force:
        raise ValueError(
            f"{out_dir} foi gerado com outro prompt. Use outro diretório ou force=True."
        )

    manifest: dict[str, Any] = {
        "model": model_info(model),
        "dataset": dataset.manifest() if dataset else previous.get("dataset"),
        "n_docs": len(docs),
        "doc_ids": [d.id for d in docs],
        "prompt_sha256": prompt_hash,
        "package_version": __version__,
        "python": platform.python_version(),
        "started_at": previous.get("started_at") or _now(),
        "sessions": [*previous.get("sessions", []), {"started_at": _now()}],
    }

    lock = threading.Lock()

    def one(doc: Document) -> None:
        rec = _record(doc, model, build_prompt(doc.schema, prompt_template), retries, backoff_s)
        rec["finished_at"] = _now()
        doc_path(out_dir, doc.id).write_text(
            json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        if on_done is not None:
            with lock:
                on_done(rec)

    todo = list(_pending(docs, out_dir, force, retry_errors))
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        list(ex.map(one, todo))

    manifest["sessions"][-1] |= {"finished_at": _now(), "n_called": len(todo)}
    manifest["finished_at"] = _now()
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_dir


def load_run(out_dir: Path) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """Manifesto e registros por id de um diretório gravado por `run`."""
    manifest = json.loads((out_dir / MANIFEST).read_text(encoding="utf-8"))
    records = {}
    for path in sorted(out_dir.glob("*.json")):
        if path.name in (MANIFEST, "report.json"):
            continue
        rec = json.loads(path.read_text(encoding="utf-8"))
        records[rec["id"]] = rec
    return manifest, records


__all__ = ["MANIFEST", "load_run", "model_info", "run", "sha256_file"]
