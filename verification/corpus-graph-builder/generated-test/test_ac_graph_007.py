# hotdocs-criterion: sha256:6c06fb82121c617da45ecf477b5a30897fb96db168d5a72511265ba4c7fb7b02
import importlib
import json
from pathlib import Path

import pytest

import corpus_graph_builder


def _main():
    cli = getattr(corpus_graph_builder, "cli", None)
    if cli is not None and callable(getattr(cli, "main", None)):
        return cli.main
    if hasattr(corpus_graph_builder, "__path__"):
        try:
            mod = importlib.import_module("corpus_graph_builder.cli")
            if callable(getattr(mod, "main", None)):
                return mod.main
        except ImportError:
            pass
    main = getattr(corpus_graph_builder, "main", None)
    assert callable(main), "corpus_graph_builder exposes no main"
    return main


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _make_corpus(repo_root):
    comp_dir = repo_root / "specs" / "components" / "a"
    _write(
        comp_dir / "component.md",
        "---\n"
        "id: comp-a\n"
        "title: Component A\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: []\n"
        "uses_var: []\n"
        "sealed: true\n"
        "source_path: legacy/a/\n"
        "---\n"
        "\n"
        "# Component A\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A small fixture component.\n",
    )
    _write(
        comp_dir / "requirements" / "R-A-001.md",
        "# R-A-001\n"
        "\n"
        "**R-A-001** - The component MUST do a thing.\n",
    )
    _write(
        comp_dir / "acceptance" / "AC-A-001.md",
        "# AC-A-001\n"
        "\n"
        "Covers: R-A-001\n"
        "Kind: generated-test\n",
    )
    return repo_root


def _printed_path_matches(out, expected):
    lines = [line.strip() for line in out.splitlines() if line.strip()]
    assert lines, "nothing printed to stdout"
    expected_resolved = expected.resolve()
    for line in lines:
        try:
            if Path(line).resolve() == expected_resolved:
                return True
        except (OSError, ValueError):
            pass
        if line == str(expected) or line.endswith(str(expected)):
            return True
    return False


def _assert_built(rc, repo_root, capsys):
    out = capsys.readouterr().out
    assert isinstance(rc, int)
    assert rc == 0
    graph_file = repo_root / "verification" / "corpus-graph.json"
    assert graph_file.is_file()
    json.loads(graph_file.read_text(encoding="utf-8"))
    assert _printed_path_matches(out, graph_file), out


def test_build_with_each_repo_root_form_returns_0_writes_and_prints_path(
    tmp_path, monkeypatch, capsys
):
    repo_root = _make_corpus(tmp_path / "repo")
    graph_file = repo_root / "verification" / "corpus-graph.json"
    main = _main()

    other = tmp_path / "elsewhere"
    other.mkdir()
    monkeypatch.chdir(other)

    capsys.readouterr()
    rc = main(["build", "--repo-root=" + str(repo_root)])
    _assert_built(rc, repo_root, capsys)

    graph_file.unlink()
    rc = main(["build", "--repo-root", str(repo_root)])
    _assert_built(rc, repo_root, capsys)

    graph_file.unlink()
    monkeypatch.chdir(repo_root)
    rc = main(["build"])
    _assert_built(rc, repo_root, capsys)

    assert not (other / "verification" / "corpus-graph.json").exists()


def test_build_with_invalid_provenance_json_returns_1(tmp_path, monkeypatch):
    repo_root = _make_corpus(tmp_path / "repo")
    _write(repo_root / "verification" / "a" / ".provenance.json", "{not json")
    monkeypatch.chdir(tmp_path)

    rc = _main()(["build", "--repo-root=" + str(repo_root)])

    assert isinstance(rc, int)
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
    repo_root = _make_corpus(tmp_path / "repo")
    monkeypatch.chdir(repo_root)

    rc = _main()(list(argv))

    assert isinstance(rc, int)
    assert rc == 2