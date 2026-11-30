# hotdocs-criterion: sha256:70e69174f02a48e040eba91413cbae47a95ffbc38f697344280cf9f535163ec8
import importlib
import json
from pathlib import Path

import docs_site_renderer

MISSING_SUFFIX = (
    "verification/corpus-graph.json is missing; run hotdocs corpus-graph build first"
)


def _main():
    main = getattr(docs_site_renderer, "main", None)
    if callable(main):
        return main
    cli = importlib.import_module("docs_site_renderer.cli")
    return cli.main


def _valid_graph():
    return {
        "nodes": {
            "P-ZERO-EDIT": {"type": "capability"},
            "comp-foo": {
                "type": "component",
                "verification": None,
                "provenance": None,
                "size_status": "unknown",
                "sealed": False,
                "pinned_overrides": [],
                "owners": ["pipeline-team"],
                "documents": {"component.md": "# Foo\n\nA component.\n"},
            },
            "comp-bar": {
                "type": "component",
                "verification": None,
                "provenance": None,
                "size_status": "ok",
                "sealed": True,
                "pinned_overrides": [],
                "owners": [],
                "documents": {},
            },
            "VAR-FOO-URL": {"type": "var"},
        },
        "edges": [
            {"from": "comp-foo", "to": "P-ZERO-EDIT", "kind": "realizes"},
            {"from": "comp-foo", "to": "VAR-FOO-URL", "kind": "uses_var"},
            {"from": "comp-foo", "to": "comp-bar", "kind": "depends_on"},
        ],
        "aggregates": {
            "orphan_capability_rate": 0.0,
            "orphan_component_rate": 0.0,
            "orphan_var_rate": 0.0,
        },
    }


def _write_graph(repo_root):
    verification = Path(repo_root) / "verification"
    verification.mkdir(parents=True, exist_ok=True)
    (verification / "corpus-graph.json").write_text(
        json.dumps(_valid_graph(), sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )


def test_valid_graph_renders_site_and_returns_0(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_graph(repo_root)
    out = tmp_path / "out"
    work = tmp_path / "cwd"
    work.mkdir()
    monkeypatch.chdir(work)

    code = _main()(["--repo-root=" + str(repo_root), "--out=" + str(out)])

    assert code == 0
    assert out.is_dir()
    assert (out / "index.html").is_file()
    html = (out / "index.html").read_text(encoding="utf-8")
    assert "comp-foo" in html


def test_missing_graph_returns_1_with_one_error_line(tmp_path, monkeypatch, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    work = tmp_path / "cwd"
    work.mkdir()
    monkeypatch.chdir(work)
    main = _main()
    capsys.readouterr()

    code = main(["--repo-root=" + str(repo_root)])

    captured = capsys.readouterr()
    assert code == 1
    lines = captured.err.splitlines()
    assert len(lines) == 1, captured.err
    line = lines[0]
    assert line.startswith("error: ")
    assert line.endswith(MISSING_SUFFIX)
    assert "  " not in line
    assert captured.err.rstrip("\n") == line


def test_unknown_flag_returns_2(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert _main()(["--bogus"]) == 2


def test_flag_without_value_returns_2(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert _main()(["--out"]) == 2


def test_usage_errors_return_2_even_with_valid_graph_in_cwd(tmp_path, monkeypatch):
    _write_graph(tmp_path)
    monkeypatch.chdir(tmp_path)
    main = _main()
    assert main(["--bogus"]) == 2
    assert main(["--out"]) == 2