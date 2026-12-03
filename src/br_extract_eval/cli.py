"""CLI: br-extract-eval {models,run,report,regress}."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

DEFAULT_CORRECTIONS = Path("data/corrections")


def _build_parser() -> argparse.ArgumentParser:
    from . import __version__
    from .datasets import DATASETS

    p = argparse.ArgumentParser(
        prog="br-extract-eval",
        description="Avalia extração estruturada em documentos brasileiros, campo a campo.",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    m = sub.add_parser("models", help="lista os modelos configurados em models.toml")
    m.add_argument("--config", type=Path, default=Path("models.toml"))

    r = sub.add_parser("run", help="roda um modelo no dataset e grava saídas, custo e latência")
    r.add_argument("--model", required=True, help="nome do bloco em models.toml")
    r.add_argument("--config", type=Path, default=Path("models.toml"))
    r.add_argument("--dataset", choices=DATASETS, default="br-doc")
    r.add_argument("--split", default="test")
    r.add_argument("--data-dir", type=Path, help="pasta do dataset (padrão: data/raw/<dataset>)")
    r.add_argument("--limit", type=int, help="só os N primeiros documentos")
    r.add_argument("--workers", type=int, default=1, help="chamadas em paralelo")
    r.add_argument("--out", type=Path, default=Path("outputs"))
    again = r.add_mutually_exclusive_group()
    again.add_argument("--retry-errors", action="store_true", help="refaz os que falharam")
    again.add_argument("--force", action="store_true", help="refaz todos")

    rep = sub.add_parser("report", help="gera o relatório por campo de um run")
    rep.add_argument("run_dir", type=Path, help="pasta gravada por `run`")
    rep.add_argument("--data-dir", type=Path)
    rep.add_argument(
        "--corrections",
        type=Path,
        help="correções do gabarito (padrão: data/corrections/<dataset>.json, se existir)",
    )
    rep.add_argument("--no-corrections", action="store_true", help="usa o gabarito original")
    rep.add_argument("--out", type=Path, help="pasta de report.json e report.md (padrão: run_dir)")

    reg = sub.add_parser("regress", help="falha se algum campo piorar além do limite")
    reg.add_argument("baseline", type=Path)
    reg.add_argument("current", type=Path)
    reg.add_argument("--max-drop", type=float, default=0.02)
    return p


def _cmd_run(args) -> int:
    from .datasets import load_dataset, resolve_dataset
    from .env import load_dotenv
    from .models import load_model
    from .runner import run

    load_dotenv()
    spec = resolve_dataset(args.dataset, args.split, args.data_dir)
    docs = load_dataset(args.dataset, args.split, data_dir=args.data_dir, limit=args.limit)
    model = load_model(args.model, args.config)
    out_dir = args.out / f"{args.dataset}-{args.split}" / args.model

    def progress(rec):
        status = "erro" if rec.get("error") else f"{rec['latency_s']:.1f}s"
        print(f"{rec['id']}\t{rec['type']}\t{status}", flush=True)

    run(
        model,
        docs,
        out_dir,
        dataset=spec,
        workers=args.workers,
        force=args.force,
        retry_errors=args.retry_errors,
        on_done=progress,
    )
    print(f"→ {out_dir}")
    return 0


def _cmd_report(args) -> int:
    import json

    from .report import build_report, to_markdown, write_report

    corrections = None
    if not args.no_corrections:
        corrections = args.corrections
        if corrections is None:
            manifest = json.loads((args.run_dir / "run.json").read_text(encoding="utf-8"))
            default = DEFAULT_CORRECTIONS / f"{manifest['dataset']['name']}.json"
            corrections = default if default.is_file() else None
    report = build_report(args.run_dir, corrections=corrections, data_dir=args.data_dir)
    write_report(report, args.out or args.run_dir)
    print(to_markdown(report), end="")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)

    if args.command == "models":
        from .models import load_configs

        for name, cfg in load_configs(args.config).items():
            print(f"{name}\t{cfg.provider}\t{cfg.model}")
        return 0

    if args.command == "run":
        return _cmd_run(args)

    if args.command == "report":
        return _cmd_report(args)

    if args.command == "regress":
        from .report import regress

        return 0 if regress(args.baseline, args.current, args.max_drop) else 1

    return 2


if __name__ == "__main__":
    sys.exit(main())
