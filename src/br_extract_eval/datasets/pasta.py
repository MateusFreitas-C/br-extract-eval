"""Conjunto de documentos em uma pasta: arquivos, gabarito e um ``dataset.toml``.

    meu-conjunto/
      dataset.toml     nome, campos com tipo por tipo de documento, leitura, gabarito, prompt
      gabarito.jsonl   ou gabarito.csv
      docs/            PNG, JPEG ou PDF (PDF precisa do extra [pdf])

Exemplo de ``dataset.toml``::

    nome = "minhas-notas"
    plugins = ["tipos.py"]        # opcional: módulos que chamam comparators.register_kind
    prompt = "..."                # opcional: texto com {schema}; ou prompt_arquivo = "prompt.txt"

    [leitura]
    dpi = 150
    max_paginas = 20
    lado_max = 2000               # reduz imagens maiores que isso (JPEG)
    ids_anonimos = true           # ids viram doc-0001, doc-0002... na ordem do gabarito

    [gabarito]
    arquivo = "gabarito.jsonl"
    nulos = ["", "None", "null"]  # valores lidos como campo vazio
    ignorar = ["(?)"]             # valor com esta marca sai da conta naquele documento

    [tipos.nfe.campos]
    chave_acesso = { tipo = "chave_nfe", descricao = "Chave de acesso, 44 dígitos" }
    emitente = { tipo = "texto", similaridade = "tokens", threshold = 0.8 }
    valor_total = { tipo = "moeda" }

    [tipos.nfe.campos.tipo_documento]
    tipo = "enum"
    valores = ["NF-e", "NFC-e"]
    sinonimos = { "NFC-e" = ["cupom fiscal"] }

    [tipos.nfe.campos.itens]
    tipo = "lista"
    chaves = ["valor_total"]      # campos usados no pareamento dos itens
    texto = "descricao"           # campo de texto que desempata o pareamento
    subcampos = { descricao = "texto", quantidade = "quantidade", valor_total = "moeda" }

Gabarito JSONL: um objeto por linha com ``id``, ``tipo`` (opcional se só há um tipo),
``arquivos`` (ou ``arquivo``; padrão: ``docs/<id>.*``), ``gabarito`` (campo -> valor) e, se
preciso, ``ignorar`` (campos que não se avaliam naquele documento).

Gabarito CSV: uma coluna por campo, mais as colunas dadas em ``[gabarito]``: ``coluna_id``
(padrão ``id``), ``coluna_tipo`` (ou ``tipo`` fixo), ``coluna_arquivo`` (opcional) e ``colunas``
(coluna do CSV -> nome do campo, quando diferem). Campos ``lista`` só cabem em JSONL.

Tudo o que não é ``tipo``, ``descricao`` ou ``valores`` na tabela de um campo vai como parâmetro
para o comparador (``threshold``, ``similaridade``, ``sinonimos``, ``sep``, ``tol``...).
``zero_e_vazio = true`` faz 0 e campo vazio valerem o mesmo (ex.: desconto).
"""

from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import os
import sys
import tomllib
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .base import Document
from .canonical import FieldSpec
from .pdf import DEFAULT_DPI, SUFFIXES, load_pages, page_count

CONFIG = "dataset.toml"
SPLIT = "todos"
LIST_KIND = "lista"
DEFAULT_NULLS = ("", "None", "null")
DEFAULT_IGNORE = ("(?)",)
_META_KEYS = {"tipo", "descricao", "valores"}
_LIST_KEYS = {"tipo", "descricao", "subcampos", "chaves", "texto", "limiar", "obrigatorios"}
_NUMBER_KINDS = {"moeda", "quantidade", "inteiro"}


class DatasetError(ValueError):
    """``dataset.toml`` ou gabarito inválido; a mensagem lista todos os problemas achados."""


@dataclass(frozen=True)
class GoldRow:
    id: str
    doc_type: str
    files: tuple[Path, ...]
    values: dict[str, Any]
    ignored: frozenset[str]


@dataclass
class Pasta:
    root: Path
    name: str
    fields: dict[str, dict[str, FieldSpec]]  # tipo de documento -> campo -> spec
    schemas: dict[str, dict[str, Any]]  # tipo de documento -> JSON Schema para o modelo
    gold_file: Path
    gold_opts: dict[str, Any]
    dpi: int = DEFAULT_DPI
    max_pages: int | None = None
    max_side: int | None = None
    anonymous_ids: bool = False
    prompt: str | None = None
    plugins: list[Path] = field(default_factory=list)


# --- dataset.toml -----------------------------------------------------------------------------


def is_pasta(path: str | Path) -> bool:
    return (Path(path) / CONFIG).is_file()


def _field(name: str, raw: Any, errors: list[str], where: str) -> tuple[FieldSpec, dict]:
    from ..comparators import KINDS

    if isinstance(raw, str):
        raw = {"tipo": raw}
    if not isinstance(raw, dict) or "tipo" not in raw:
        errors.append(f"{where}.{name}: precisa de 'tipo'")
        return FieldSpec(name, "texto"), {}
    kind, desc = raw["tipo"], raw.get("descricao", "")
    if kind == LIST_KIND:
        return _list_field(name, raw, errors, where)
    if kind not in KINDS:
        errors.append(f"{where}.{name}: tipo '{kind}' desconhecido (tipos: {sorted(KINDS)})")
        return FieldSpec(name, "texto"), {}
    params = {k: v for k, v in raw.items() if k not in _META_KEYS}
    if kind == "enum":
        params.setdefault("sinonimos", {})  # sem acento, sem pontuação, sem maiúsculas
    prop: dict[str, Any] = {"type": ["number" if kind in _NUMBER_KINDS else "string", "null"]}
    if kind == "data":
        desc = f"{desc} (formato AAAA-MM-DD)".strip()
    if kind == "conjunto":
        desc = f"{desc} (vários valores separados por vírgula)".strip()
    if desc:
        prop["description"] = desc
    if "valores" in raw:
        prop["enum"] = [*raw["valores"], None]
    return FieldSpec(name, kind, params), prop


def _list_field(name: str, raw: dict, errors: list[str], where: str) -> tuple[FieldSpec, dict]:
    subs = raw.get("subcampos")
    if not isinstance(subs, dict) or not subs:
        errors.append(f"{where}.{name}: lista precisa de 'subcampos'")
        return FieldSpec(name, LIST_KIND), {}
    if extra := set(raw) - _LIST_KEYS:
        errors.append(f"{where}.{name}: chaves desconhecidas em lista: {sorted(extra)}")
    kinds, props = {}, {}
    for sub, sraw in subs.items():
        spec, prop = _field(sub, sraw, errors, f"{where}.{name}.subcampos")
        if spec.kind == LIST_KIND:
            errors.append(f"{where}.{name}.{sub}: lista dentro de lista não é suportada")
        kinds[sub], props[sub] = spec.kind, prop
    keys = raw.get("chaves", list(subs))
    if missing := [k for k in [*keys, raw.get("texto")] if k is not None and k not in subs]:
        errors.append(f"{where}.{name}: chaves/texto fora dos subcampos: {missing}")
    params = {
        "fields": kinds,
        "keys": {k: kinds.get(k, "texto") for k in keys},
        "text_key": raw.get("texto"),
        "threshold": raw.get("limiar", 0.6),
        "required": raw.get("obrigatorios"),
    }
    prop = {
        "type": ["array", "null"],
        "items": {"type": "object", "properties": props, "required": list(props)},
    }
    if desc := raw.get("descricao"):
        prop["description"] = desc
    return FieldSpec(name, LIST_KIND, params), prop


def load_config(root: str | Path) -> Pasta:
    root = Path(root)
    path = root / CONFIG
    if not path.is_file():
        raise DatasetError(f"{path} não encontrado")
    try:
        cfg = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        raise DatasetError(f"{path}: TOML inválido: {e}") from None
    errors: list[str] = []
    # Os plugins vêm antes dos campos: eles registram tipos que os campos usam.
    plugins = [root / p for p in cfg.get("plugins", [])]
    if absent := [p.name for p in plugins if not p.is_file()]:
        errors.append(f"plugins não encontrados: {absent}")
    else:
        _import_plugins(plugins)
    name = cfg.get("nome")
    if not name or not isinstance(name, str) or "/" in name:
        errors.append("'nome' obrigatório, sem '/'")
    tipos = cfg.get("tipos")
    if not isinstance(tipos, dict) or not tipos:
        errors.append("[tipos.<tipo>.campos] obrigatório, com pelo menos um campo")
        tipos = {}
    fields: dict[str, dict[str, FieldSpec]] = {}
    schemas: dict[str, dict[str, Any]] = {}
    for t, tcfg in tipos.items():
        campos = (tcfg or {}).get("campos") if isinstance(tcfg, dict) else None
        if not isinstance(campos, dict) or not campos:
            errors.append(f"tipos.{t}: sem campos")
            continue
        fields[t], props = {}, {}
        for n, raw in campos.items():
            fields[t][n], props[n] = _field(n, raw, errors, f"tipos.{t}.campos")
        schemas[t] = {
            "type": "object",
            "properties": props,
            "required": list(props),
            "additionalProperties": False,
        }
    leitura = cfg.get("leitura", {})
    gab = dict(cfg.get("gabarito", {}))
    gold_name = gab.pop("arquivo", None)
    if gold_name is None:
        found = [p for p in ("gabarito.jsonl", "gabarito.csv") if (root / p).is_file()]
        gold_name = found[0] if found else "gabarito.jsonl"
    gold_file = root / gold_name
    if not gold_file.is_file():
        errors.append(f"gabarito {gold_file.name} não encontrado")
    elif gold_file.suffix.lower() not in (".jsonl", ".csv"):
        errors.append("o gabarito precisa ser .jsonl ou .csv")
    prompt = cfg.get("prompt")
    if (pfile := cfg.get("prompt_arquivo")) is not None:
        if not (root / pfile).is_file():
            errors.append(f"prompt_arquivo {pfile} não encontrado")
        else:
            prompt = (root / pfile).read_text(encoding="utf-8")
    if prompt is not None and "{schema}" not in prompt:
        errors.append("o prompt precisa ter {schema}")
    if errors:
        raise DatasetError(f"{path}:\n  - " + "\n  - ".join(errors))
    return Pasta(
        root=root,
        name=name,
        fields=fields,
        schemas=schemas,
        gold_file=gold_file,
        gold_opts=gab,
        dpi=int(leitura.get("dpi", DEFAULT_DPI)),
        max_pages=leitura.get("max_paginas"),
        max_side=leitura.get("lado_max"),
        anonymous_ids=bool(leitura.get("ids_anonimos", False)),
        prompt=prompt,
        plugins=plugins,
    )


def _import_plugins(paths: list[Path]) -> None:
    """Importa cada plugin uma vez (ele registra seus tipos com ``register_kind``)."""
    for path in paths:
        digest = hashlib.sha1(str(path.resolve()).encode()).hexdigest()[:10]
        mod_name = f"br_extract_eval_plugin_{digest}"
        if mod_name in sys.modules:
            continue
        spec = importlib.util.spec_from_file_location(mod_name, path)
        if spec is None or spec.loader is None:
            raise DatasetError(f"plugin {path} não pôde ser carregado")
        module = importlib.util.module_from_spec(spec)
        sys.modules[mod_name] = module
        try:
            spec.loader.exec_module(module)
        except Exception:
            del sys.modules[mod_name]
            raise


# --- gabarito ---------------------------------------------------------------------------------


def _clean(value: Any, nulls: set[str], marks: tuple[str, ...]) -> tuple[Any, bool]:
    """(valor, ignorar). Texto nulo vira None; texto com marca de incerteza é ignorado."""
    if isinstance(value, str):
        if any(m in value for m in marks):
            return None, True
        if value.strip().casefold() in nulls:
            return None, False
    return value, False


def _find_files(root: Path, doc_id: str) -> tuple[Path, ...]:
    docs = root / "docs"
    found = sorted(
        p for p in docs.glob(f"{_glob_escape(doc_id)}.*") if p.suffix.lower() in SUFFIXES
    )
    return tuple(found)


def _glob_escape(s: str) -> str:
    return "".join(f"[{c}]" if c in "*?[]" else c for c in s)


def _raw_rows(pasta: Pasta) -> list[dict[str, Any]]:
    """Linhas do gabarito como {id, tipo, arquivos, gabarito}, antes da limpeza."""
    opts = pasta.gold_opts
    if pasta.gold_file.suffix.lower() == ".jsonl":
        rows = []
        for n, line in enumerate(pasta.gold_file.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as e:
                raise DatasetError(
                    f"{pasta.gold_file.name}, linha {n}: JSON inválido ({e})"
                ) from None
            arquivos = obj.get("arquivos", obj.get("arquivo"))
            rows.append(
                {
                    "line": n,
                    "id": str(obj.get("id", "")).strip(),
                    "tipo": obj.get("tipo", opts.get("tipo")),
                    "arquivos": [arquivos] if isinstance(arquivos, str) else arquivos,
                    "gabarito": obj.get("gabarito", {}),
                    "ignorar": obj.get("ignorar", []),
                }
            )
        return rows
    id_col = opts.get("coluna_id", "id")
    type_col, file_col = opts.get("coluna_tipo"), opts.get("coluna_arquivo")
    rename = opts.get("colunas", {})
    special = {id_col, type_col, file_col}
    rows = []
    with pasta.gold_file.open(encoding=opts.get("encoding", "utf-8-sig"), newline="") as f:
        reader = csv.DictReader(f, delimiter=opts.get("separador", ","))
        if reader.fieldnames is None or id_col not in reader.fieldnames:
            raise DatasetError(f"{pasta.gold_file.name}: coluna de id '{id_col}' não encontrada")
        for n, rec in enumerate(reader, 2):
            rows.append(
                {
                    "line": n,
                    "id": (rec.get(id_col) or "").strip(),
                    "tipo": rec.get(type_col) if type_col else opts.get("tipo"),
                    "arquivos": [rec[file_col]] if file_col and rec.get(file_col) else None,
                    "gabarito": {
                        rename.get(k, k): v for k, v in rec.items() if k not in special and k
                    },
                }
            )
    return rows


def read_gold(pasta: Pasta) -> tuple[list[GoldRow], list[str]]:
    """Linhas válidas do gabarito e a lista de problemas (linha sem id, id repetido, sem arquivo,
    tipo desconhecido, campo do schema sem coluna). Não levanta erro: ``check`` mostra tudo."""
    opts = pasta.gold_opts
    nulls = {s.casefold() for s in opts.get("nulos", DEFAULT_NULLS)}
    marks = tuple(opts.get("ignorar", DEFAULT_IGNORE))
    problems: list[str] = []
    rows: list[GoldRow] = []
    raw = _raw_rows(pasta)
    counts = Counter(r["id"] for r in raw)
    single_type = next(iter(pasta.fields)) if len(pasta.fields) == 1 else None
    missing_cols: set[tuple[str, str]] = set()
    for r in raw:
        where = f"linha {r['line']}"
        if not r["id"]:
            problems.append(f"{where}: sem id")
            continue
        if counts[r["id"]] > 1:
            problems.append(f"{where}: id repetido ({counts[r['id']]} linhas com o mesmo id)")
            continue
        if "/" in r["id"] or r["id"] in (".", ".."):
            problems.append(f"{where}: id inválido para nome de arquivo")
            continue
        t = r["tipo"] or single_type
        if t not in pasta.fields:
            problems.append(f"{where}: tipo {t!r} sem campos no dataset.toml")
            continue
        files = (
            tuple(pasta.root / a for a in r["arquivos"])
            if r["arquivos"]
            else _find_files(pasta.root, r["id"])
        )
        if not files:
            problems.append(f"{where}: nenhum arquivo em docs/ para este id")
            continue
        if absent := [p.name for p in files if not p.is_file()]:
            problems.append(f"{where}: arquivo não encontrado: {absent}")
            continue
        values, ignored = {}, set(r.get("ignorar") or [])
        if unknown := ignored - set(pasta.fields[t]):
            problems.append(f"{where}: 'ignorar' com campos fora do schema: {sorted(unknown)}")
        for name, spec in pasta.fields[t].items():
            if name not in r["gabarito"]:
                missing_cols.add((t, name))
            v, ign = _clean(r["gabarito"].get(name), nulls, marks)
            if spec.kind == LIST_KIND and isinstance(v, str):
                problems.append(f"{where}: {name} é lista e veio como texto (use JSONL)")
            if ign:
                ignored.add(name)
            values[name] = v
        rows.append(GoldRow(r["id"], t, files, values, frozenset(ignored)))
    problems += [
        f"campo {t}.{n} não aparece no gabarito (conta como vazio)" for t, n in sorted(missing_cols)
    ]
    return rows, problems


# --- carga ------------------------------------------------------------------------------------


def load(root: str | Path, *, limit: int | None = None, strict: bool = True) -> list[Document]:
    """Documentos da pasta. Com ``strict``, qualquer linha descartada do gabarito é erro."""
    pasta = load_config(root)
    rows, problems = read_gold(pasta)
    dropped = [p for p in problems if not p.startswith("campo ")]
    if strict and dropped:
        raise DatasetError(
            f"{pasta.gold_file}: {len(dropped)} linha(s) com problema; rode "
            f"`br-extract-eval check {pasta.root}`:\n  - " + "\n  - ".join(dropped[:10])
        )
    docs = []
    for i, row in enumerate(rows[:limit] if limit else rows, 1):
        files, kw = row.files, {"dpi": pasta.dpi, "max_pages": pasta.max_pages,
                                "max_side": pasta.max_side}  # fmt: skip
        docs.append(
            Document(
                id=f"doc-{i:04d}" if pasta.anonymous_ids else row.id,
                doc_type=row.doc_type,
                source=lambda files=files, kw=kw: load_pages(files, **kw),
                schema=pasta.schemas[row.doc_type],
                expected=row.values,
                fields=pasta.fields[row.doc_type],
                ignored=row.ignored,
            )
        )
    return docs


def fingerprint(root: str | Path) -> str:
    """sha256 do conjunto: ``dataset.toml``, gabarito, plugins, prompt e todos os documentos."""
    root = Path(root)
    pasta = load_config(root)
    files = {root / CONFIG, pasta.gold_file, *pasta.plugins}
    docs_dir = root / "docs"
    if docs_dir.is_dir():
        files |= {p for p in docs_dir.rglob("*") if p.is_file()}
    rows, _ = read_gold(pasta)
    files |= {f for r in rows for f in r.files}
    h = hashlib.sha256()
    for p in sorted(files, key=lambda p: os.path.relpath(p, root)):
        fh = hashlib.sha256(p.read_bytes()).hexdigest()
        h.update(f"{Path(os.path.relpath(p, root)).as_posix()}\0{fh}\n".encode())
    return h.hexdigest()


def check(root: str | Path) -> dict[str, Any]:
    """Resumo para conferir um conjunto antes de rodar, sem nenhum valor de campo."""
    pasta = load_config(root)
    rows, problems = read_gold(pasta)
    per_field: dict[str, dict[str, Any]] = {}
    for t, specs in pasta.fields.items():
        trows = [r for r in rows if r.doc_type == t]
        for name, spec in specs.items():
            per_field[f"{t}.{name}"] = {
                "tipo": spec.kind,
                "preenchidos": sum(
                    r.values.get(name) not in (None, "", []) and name not in r.ignored
                    for r in trows
                ),
                "vazios": sum(
                    r.values.get(name) in (None, "", []) and name not in r.ignored for r in trows
                ),  # fmt: skip
                "ignorados": sum(name in r.ignored for r in trows),
            }
    pages = None
    try:
        pages = [page_count(r.files) for r in rows]
    except ImportError:
        pass
    return {
        "nome": pasta.name,
        "documentos": len(rows),
        "por_tipo": dict(Counter(r.doc_type for r in rows)),
        "paginas": (
            {
                "total": sum(pages),
                "max": max(pages, default=0),
                "cortados": sum(p > pasta.max_pages for p in pages) if pasta.max_pages else 0,
            }
            if pages is not None
            else None
        ),  # fmt: skip
        "campos": per_field,
        "problemas": problems,
        "prompt_proprio": pasta.prompt is not None,
        "ids_anonimos": pasta.anonymous_ids,
    }


def check_markdown(res: dict[str, Any]) -> str:
    lines = [
        f"# {res['nome']}",
        "",
        f"{res['documentos']} documentos válidos: "
        + ", ".join(f"{t} {n}" for t, n in res["por_tipo"].items()),
    ]
    if (pg := res["paginas"]) is not None:
        extra = f", {pg['cortados']} acima de max_paginas" if pg["cortados"] else ""
        lines.append(f"{pg['total']} páginas (máximo {pg['max']} num documento{extra})")
    lines += [
        "",
        "| Campo | Tipo | Preenchidos | Vazios | Ignorados |",
        "| --- | --- | --- | --- | --- |",
    ]
    for name, c in res["campos"].items():
        lines.append(
            f"| {name} | {c['tipo']} | {c['preenchidos']} | {c['vazios']} | {c['ignorados']} |"
        )
    if res["problemas"]:
        lines += ["", f"## Problemas ({len(res['problemas'])})", ""]
        lines += [f"- {p}" for p in res["problemas"]]
    else:
        lines += ["", "Nenhum problema."]
    return "\n".join(lines) + "\n"
