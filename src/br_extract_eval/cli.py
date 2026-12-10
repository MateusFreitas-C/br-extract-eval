"""CLI: br-extract-eval {models,check,run,report,regress,rank}."""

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
    r.add_argument(
        "--dataset",
        default="br-doc",
        help=f"{' | '.join(DATASETS)} ou o caminho de uma pasta com dataset.toml",
    )
    r.add_argument("--split", default="test", help="split do br-doc (pastas não têm split)")
    r.add_argument("--data-dir", type=Path, help="pasta do dataset (padrão: data/raw/<dataset>)")
    r.add_argument(
        "--prompt",
        type=Path,
        help="arquivo com o prompt (precisa ter {schema}); padrão: o do dataset.toml ou o embutido",
    )
    r.add_argument("--limit", type=int, help="só os N primeiros documentos")
    r.add_argument("--workers", type=int, default=1, help="chamadas em paralelo")
    r.add_argument("--out", type=Path, default=Path("outputs"))
    again = r.add_mutually_exclusive_group()
    again.add_argument("--retry-errors", action="store_true", help="refaz os que falharam")
    again.add_argument("--force", action="store_true", help="refaz todos")

    ck = sub.add_parser("check", help="confere uma pasta de dataset antes de rodar")
    ck.add_argument("path", type=Path, help="pasta com dataset.toml")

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

    reg = sub.add_parser(
        "regress",
        help="compara com um baseline e falha (código 1) se algum campo piorar de verdade",
        description="Código de saída: 0 sem regressão, 1 com regressão, 2 rodadas não comparáveis.",
    )
    reg.add_argument("baseline", type=Path, help="report.json do baseline (ou a pasta dele)")
    reg.add_argument("current", type=Path, help="report.json da rodada atual (ou a pasta dele)")
    reg.add_argument(
        "--max-drop",
        type=float,
        default=0.02,
        help="queda máxima tolerada no acerto, em fração (padrão 0.02 = 2 p.p.)",
    )
    reg.add_argument(
        "--ignore-ci",
        action="store_true",
        help="falha por qualquer queda acima do limite, mesmo dentro do ruído",
    )
    reg.add_argument("--out", type=Path, help="pasta para regress.json e regress.md")

    rk = sub.add_parser("rank", help="ranking de modelos por tipo de documento e por campo")
    rk.add_argument("reports", type=Path, nargs="+", help="report.json (ou pastas) a comparar")
    rk.add_argument("--out", type=Path, help="pasta para ranking.json e ranking.md")
    return p


def _cmd_run(args) -> int:
    from .datasets import dataset_prompt, load_spec, resolve_dataset
    from .env import load_dotenv
    from .models import load_model
    from .models.prompt import DEFAULT_PROMPT
    from .runner import run

    load_dotenv()
    spec = resolve_dataset(args.dataset, args.split, args.data_dir)
    docs = load_spec(spec, limit=args.limit)
    if args.prompt is not None:
        prompt = args.prompt.read_text(encoding="utf-8")
        if "{schema}" not in prompt:
            print(f"{args.prompt}: o prompt precisa ter {{schema}}", file=sys.stderr)
            return 2
    else:
        prompt = dataset_prompt(spec) or DEFAULT_PROMPT
    model = load_model(args.model, args.config)
    out_dir = args.out / spec.run_label / args.model

    def progress(rec):
        status = "erro" if rec.get("error") else f"{rec['latency_s']:.1f}s"
        print(f"{rec['id']}\t{rec['type']}\t{status}", flush=True)

    run(
        model,
        docs,
        out_dir,
        dataset=spec,
        prompt_template=prompt,
        workers=args.workers,
        force=args.force,
        retry_errors=args.retry_errors,
        on_done=progress,
    )
    print(f"→ {out_dir}")
    return 0


def _cmd_check(args) -> int:
    from .datasets.pasta import DatasetError, check, check_markdown

    try:
        res = check(args.path)
    except DatasetError as e:
        print(e, file=sys.stderr)
        return 2
    print(check_markdown(res), end="")
    return 1 if res["problemas"] else 0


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


def _cmd_regress(args) -> int:
    from .compare import (
        REGRESS_JSON,
        REGRESS_MD,
        NotComparableError,
        load_report,
        regress,
        regress_markdown,
        write_json_md,
    )

    try:
        result = regress(
            load_report(args.baseline),
            load_report(args.current),
            max_drop=args.max_drop,
            ignore_ci=args.ignore_ci,
        )
    except NotComparableError as e:
        print(f"rodadas não comparáveis: {e}", file=sys.stderr)
        return 2
    md = regress_markdown(result)
    if args.out:
        write_json_md(result, md, args.out, REGRESS_JSON, REGRESS_MD)
    print(md, end="")
    return 0 if result["passed"] else 1


def _cmd_rank(args) -> int:
    from .compare import (
        RANKING_JSON,
        RANKING_MD,
        NotComparableError,
        load_report,
        rank,
        rank_markdown,
        write_json_md,
    )

    try:
        ranking = rank([load_report(p) for p in args.reports])
    except NotComparableError as e:
        print(f"rodadas não comparáveis: {e}", file=sys.stderr)
        return 2
    md = rank_markdown(ranking)
    if args.out:
        write_json_md(ranking, md, args.out, RANKING_JSON, RANKING_MD)
    print(md, end="")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)

    if args.command == "models":
        from .models import load_configs

        for name, cfg in load_configs(args.config).items():
            print(f"{name}\t{cfg.provider}\t{cfg.model}")
        return 0

    if args.command == "check":
        return _cmd_check(args)

    if args.command == "run":
        return _cmd_run(args)

    if args.command == "report":
        return _cmd_report(args)

    if args.command == "regress":
        return _cmd_regress(args)

    if args.command == "rank":
        return _cmd_rank(args)

    return 2


if __name__ == "__main__":
    sys.exit(main())
