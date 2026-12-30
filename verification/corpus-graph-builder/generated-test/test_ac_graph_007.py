# hotdocs-criterion: sha256:903ad97f9a1ff8c417ea9db9a495f66d1a2853249839c78b5e5ceff9a51eebc4
import importlib
import json
from pathlib import Path

import pytest

import corpus_graph_builder


def _main():
    try:
        mod = importlib.import_module("corpus_graph_builder.cli")
        fn = getattr(mod, "main", None)
        if fn is not None:
            return fn
    except ImportError:
        pass
    return getattr(corpus_graph_builder, "main")


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _make_corpus(repo_root):
    comp_dir = repo_root / "specs" / "components" / "a"
    _write(
        comp_dir / "component.md",
        "---\n"
        + "id: comp-a\n"
        + "title: Component A\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "depends_on: []\n"
        + "realizes: []\n"
        + "uses_var: []\n"
        + "sealed: true\n"
        + "source_path: legacy/a/\n"
        + "---\n"
        + "\n"
        + "# Component A\n"
        + "\n"
        + "## Purpose\n"
        + "\n"
        + "A test component.\n",
    )
    _write(
        comp_dir / "requirements" / "R-A-001.md",
        "# R-A-001\n\n**R-A-001** \u2014 A MUST do a thing.\n",
    )
    _write(
        comp_dir / "acceptance" / "AC-A-001.md",
        "# AC-A-001\n\nCovers: R-A-001\nKind: generated-test\n\n"
        + "```gherkin\nGiven a thing\nWhen it runs\nThen it works\n```\n",
    )


def _graph_path(repo_root):
    return repo_root / "verification" / "corpus-graph.json"


def _check_success(rc, capsys, repo_root):
    captured = capsys.readouterr()
    assert rc == 0
    graph_file = _graph_path(repo_root)
    assert graph_file.is_file()
    printed = captured.out.strip()
    assert printed != ""
    printed_path = (Path.cwd() / printed).resolve()
    assert printed_path == graph_file.resolve()
    data = json.loads(graph_file.read_text(encoding="utf-8"))
    assert "comp-a" in data["nodes"]


def test_build_with_each_repo_root_form_returns_0_writes_and_prints(
    tmp_path, monkeypatch, capsys
):
    main = _main()
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _make_corpus(repo_root)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    capsys.readouterr()
    rc = main(["build", "--repo-root=" + str(repo_root)])
    _check_success(rc, capsys, repo_root)

    _graph_path(repo_root).unlink()
    rc = main(["build", "--repo-root", str(repo_root)])
    _check_success(rc, capsys, repo_root)

    _graph_path(repo_root).unlink()
    monkeypatch.chdir(repo_root)
    rc = main(["build"])
    _check_success(rc, capsys, repo_root)


def test_build_with_invalid_provenance_json_returns_1(tmp_path, monkeypatch):
    main = _main()
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _make_corpus(repo_root)
    _write(repo_root / "verification" / "a" / ".provenance.json", "{not json")
    monkeypatch.chdir(tmp_path)

    rc = main(["build", "--repo-root=" + str(repo_root)])
    assert rc == 1


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["serve"],
        ["build", "--bogus"],
        ["build", "--repo-root"],
    ],
)
def test_usage_errors_return_2_without_raising(tmp_path, monkeypatch, argv):
    main = _main()
    workdir = tmp_path / "work"
    workdir.mkdir()
    monkeypatch.chdir(workdir)
    try:
        rc = main(list(argv))
    except BaseException as exc:  # noqa: BLE001
        pytest.fail("main(" + repr(argv) + ") raised " + repr(exc))
    assert rc == 2