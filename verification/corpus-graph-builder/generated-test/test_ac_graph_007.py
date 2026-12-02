# hotdocs-criterion: sha256:f0b4084ec0bf4ec7b8db2535d3c7a8ef82e488abe1cb748f31bc6a98c2bb8a9e
import importlib
from pathlib import Path

import corpus_graph_builder


def _main():
    main = getattr(corpus_graph_builder, "main", None)
    if callable(main):
        return main
    cli = importlib.import_module("corpus_graph_builder.cli")
    return cli.main


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_corpus(repo_root):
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
        "**R-A-001** — Component A MUST exist.\n",
    )
    _write(
        comp_dir / "acceptance" / "AC-A-001.md",
        "# AC-A-001\n"
        "\n"
        "Covers: R-A-001\n"
        "Kind: generated-test\n"
        "\n"
        "Given component A\n"
        "Then it exists\n",
    )


def _expected_path(repo_root):
    return (repo_root / "verification" / "corpus-graph.json").resolve()


def _printed_path_matches(out, repo_root):
    expected = _expected_path(repo_root)
    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        p = Path(line)
        if not p.is_absolute():
            p = repo_root / p
        try:
            if p.resolve() == expected:
                return True
        except OSError:
            continue
    return False


def test_build_forms_return_0_write_and_print_path(tmp_path, monkeypatch, capsys):
    repo_root = tmp_path.resolve()
    _build_corpus(repo_root)
    main = _main()
    target = repo_root / "verification" / "corpus-graph.json"

    other = tmp_path / "elsewhere"
    other.mkdir()
    monkeypatch.chdir(other)

    capsys.readouterr()
    rc = main(["build", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert rc == 0
    assert target.is_file()
    assert _printed_path_matches(out, repo_root), out
    target.unlink()

    rc = main(["build", "--repo-root", str(repo_root)])
    out = capsys.readouterr().out
    assert rc == 0
    assert target.is_file()
    assert _printed_path_matches(out, repo_root), out
    target.unlink()

    monkeypatch.chdir(repo_root)
    rc = main(["build"])
    out = capsys.readouterr().out
    assert rc == 0
    assert target.is_file()
    assert _printed_path_matches(out, repo_root), out


def test_invalid_provenance_returns_1(tmp_path, monkeypatch):
    repo_root = tmp_path.resolve()
    _build_corpus(repo_root)
    _write(repo_root / "verification" / "a" / ".provenance.json", "{not json")
    monkeypatch.chdir(repo_root)
    main = _main()
    rc = main(["build", "--repo-root=" + str(repo_root)])
    assert rc == 1


def test_usage_errors_return_2(tmp_path, monkeypatch):
    repo_root = tmp_path.resolve()
    _build_corpus(repo_root)
    monkeypatch.chdir(repo_root)
    main = _main()
    for argv in ([], ["serve"], ["build", "--bogus"], ["build", "--repo-root"]):
        rc = main(argv)
        assert rc == 2, argv