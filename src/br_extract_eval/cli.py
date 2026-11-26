"""CLI: br-extract-eval {models,run,report,regress}."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def _build_parser() -> argparse.ArgumentParser:
    from . import __version__

    p = argparse.ArgumentParser(
        prog="br-extract-eval",
        description="Avalia extração estruturada em documentos brasileiros, campo a campo.",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    m = sub.add_parser("models", help="lista os modelos configurados em models.toml")
    m.add_argument("--config", type=Path, default=Path("models.toml"))

    r = sub.add_parser("run", help="roda um modelo no dataset")
    r.add_argument("--model", required=True, help="nome do bloco em models.toml")
    r.add_argument("--config", type=Path, default=Path("models.toml"))
    r.add_argument("--data", type=Path, required=True)
    r.add_argument("--out", type=Path, default=Path("outputs"))

    rep = sub.add_parser("report", help="gera o relatório por campo")
    rep.add_argument("results", type=Path)

    reg = sub.add_parser("regress", help="falha se algum campo piorar além do limite")
    reg.add_argument("baseline", type=Path)
    reg.add_argument("current", type=Path)
    reg.add_argument("--max-drop", type=float, default=0.02)
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)

    if args.command == "models":
        from .models import load_configs

        for name, cfg in load_configs(args.config).items():
            print(f"{name}\t{cfg.provider}\t{cfg.model}")
        return 0

    if args.command == "run":
        from .models import load_model
        from .runner import run

        run(load_model(args.model, args.config), args.data, args.out)
        return 0

    if args.command == "report":
        from .report import build_report

        build_report(args.results)
        return 0

    if args.command == "regress":
        from .report import regress

        return 0 if regress(args.baseline, args.current, args.max_drop) else 1

    return 2


if __name__ == "__main__":
    sys.exit(main())
