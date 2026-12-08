import json

import pytest

from br_extract_eval.cli import main
from br_extract_eval.compare import (
    NotComparableError,
    diff,
    load_report,
    rank,
    rank_markdown,
    regress,
    regress_markdown,
)
from br_extract_eval.stats import paired_bootstrap_diff


def make_report(name, docs, *, sha="a" * 64, corr="c" * 64, prompt="p" * 64):
    """Relatório mínimo no formato do report.json: docs = {id: (tipo, {campo: acertou})}."""

    def acc(pairs):
        n = len(pairs)
        return {"n": n, "correct": sum(pairs), "accuracy": sum(pairs) / n, "ci95": [0, 1]}

    by_type = {}
    for t in dict.fromkeys(t for t, _ in docs.values()):
        rows = [fs for tt, fs in docs.values() if tt == t]
        names = dict.fromkeys(f for fs in rows for f in fs)
        by_type[t] = acc([v for fs in rows for v in fs.values()]) | {
            "fields": {f: acc([fs[f] for fs in rows if f in fs]) for f in names}
        }
    all_vals = [v for _, fs in docs.values() for v in fs.values()]
    overall = acc(all_vals) | {
        "n_docs": len(docs),
        "errors": {"leitura": all_vals.count(False), "estrutura": 0},
        "docs_all_correct": sum(all(fs.values()) for _, fs in docs.values()),
    }
    return {
        "meta": {
            "model": {"name": name, "model": f"org/{name}"},
            "dataset": {"name": "br-doc", "split": "test", "sha256": sha},
            "corrections": {"file": "br-doc.json", "sha256": corr, "applied": 1} if corr else None,
            "prompt_sha256": prompt,
            "package_version": "0.0.1",
        },
        "overall": overall,
        "by_type": by_type,
        "cost": {
            "latency_s": {"p50": 3.0, "p95": 5.0},
            "cost_usd": {"per_1000_docs": 0.27, "price_date": "2026-12-08"},
            "measured_on": ["2026-12-08"],
            "n_errors": 0,
        },
        "docs": [
            {
                "id": i,
                "type": t,
                "fields": {f: "correto" if ok else ["errado", None] for f, ok in fs.items()},
            }
            for i, (t, fs) in docs.items()
        ],
    }


def docs_from(cpf, nome, n=40):
    """n documentos de CNH; cpf e nome dizem quais índices acertam cada campo."""
    return {f"test-{i:04d}": ("cnh", {"cpf": i in cpf, "nome": i in nome}) for i in range(n)}


ALL = set(range(40))


def test_paired_diff_identical_and_deterministic():
    same = [(1, 1, 1), (0, 0, 1), (3, 3, 4)] * 10
    assert paired_bootstrap_diff(same) == (0.0, 0.0)
    worse = [(1, 0, 1)] * 5 + [(1, 1, 1)] * 20
    assert paired_bootstrap_diff(worse, seed=1) == paired_bootstrap_diff(worse, seed=1)
    lo, hi = paired_bootstrap_diff(worse)
    assert hi < 0


def test_regress_passes_on_identical_runs():
    a = make_report("base", docs_from(ALL, set(range(20))))
    b = make_report("atual", docs_from(ALL, set(range(20))))
    res = regress(a, b)
    assert res["passed"] and res["n_regressions"] == 0
    assert {r["status"] for r in res["rows"]} == {"estável"}


def test_regress_fails_on_large_consistent_drop():
    a = make_report("base", docs_from(ALL, ALL))
    b = make_report("atual", docs_from(set(range(20)), ALL))  # cpf cai de 100% para 50%
    res = regress(a, b)
    assert not res["passed"]
    failed = {(r["scope"], r.get("field")) for r in res["rows"] if r["status"] == "regrediu"}
    assert ("campo", "cpf") in failed and ("total", None) in failed
    assert "falhou" in regress_markdown(res)


def test_small_drop_within_noise_passes_unless_ignore_ci():
    base_nome = set(range(20))
    # 4 documentos passam a errar e 2 passam a acertar: −5 p.p. que o IC pareado não separa de 0
    cur_nome = (base_nome - {0, 1, 2, 3}) | {30, 31}
    a = make_report("base", docs_from(ALL, base_nome))
    b = make_report("atual", docs_from(ALL, cur_nome))
    nome = next(r for r in regress(a, b)["rows"] if r.get("field") == "nome")
    assert nome["delta"] == pytest.approx(-0.05)
    assert nome["status"] == "queda dentro do ruído"
    assert regress(a, b)["passed"]
    assert not regress(a, b, ignore_ci=True)["passed"]


@pytest.mark.parametrize(
    "kwargs, match",
    [({"sha": "b" * 64}, "dataset"), ({"corr": None}, "correções")],
)
def test_not_comparable(kwargs, match):
    a = make_report("base", docs_from(ALL, ALL))
    b = make_report("atual", docs_from(ALL, ALL), **kwargs)
    with pytest.raises(NotComparableError, match=match):
        diff(a, b)


def test_not_comparable_other_docs():
    a = make_report("base", docs_from(ALL, ALL))
    b = make_report("atual", docs_from(ALL, ALL, n=39))
    with pytest.raises(NotComparableError, match="documentos"):
        regress(a, b)


def test_other_prompt_is_a_warning():
    a = make_report("base", docs_from(ALL, ALL))
    b = make_report("atual", docs_from(ALL, ALL), prompt="q" * 64)
    assert regress(a, b)["warnings"] == ["prompt diferente entre as rodadas"]


def test_rank_orders_and_flags_real_differences():
    weak = make_report("fraco", docs_from(set(range(10)), set(range(20))))
    strong = make_report("forte", docs_from(ALL, set(range(21))))
    mid = make_report("medio", docs_from(set(range(30)), set(range(20))))
    r = rank([weak, strong, mid])
    assert [m["name"] for m in r["models"]] == ["forte", "medio", "fraco"]
    assert "vs_leader" not in r["models"][0]
    assert r["models"][2]["vs_leader"]["ci95"][1] < 0
    fields = {f["field"]: f for f in r["fields"]["cnh"]}
    assert fields["cpf"]["significant"] and fields["cpf"]["best"] == "forte"
    assert not fields["nome"]["significant"]
    md = rank_markdown(r)
    assert "test-0000" not in md and "test-0000" not in json.dumps(r)
    assert "| cpf | 40 |" in md


def test_rank_needs_distinct_names():
    a = make_report("x", docs_from(ALL, ALL))
    with pytest.raises(ValueError, match="repetidos"):
        rank([a, a])


def test_cli_exit_codes(tmp_path):
    def write(name, report):
        d = tmp_path / name
        d.mkdir()
        (d / "report.json").write_text(json.dumps(report))
        return str(d)

    base = write("base", make_report("base", docs_from(ALL, ALL)))
    same = write("same", make_report("same", docs_from(ALL, ALL)))
    worse = write("worse", make_report("worse", docs_from(set(range(20)), ALL)))
    other = write("other", make_report("other", docs_from(ALL, ALL), sha="b" * 64))

    assert main(["regress", base, same]) == 0
    assert main(["regress", base, worse, "--out", str(tmp_path / "out")]) == 1
    assert (tmp_path / "out" / "regress.md").is_file()
    assert main(["regress", base, other]) == 2
    assert main(["rank", base, worse, "--out", str(tmp_path / "rk")]) == 0
    assert load_report(tmp_path / "base")["meta"]["model"]["name"] == "base"
    assert (tmp_path / "rk" / "ranking.json").is_file()
