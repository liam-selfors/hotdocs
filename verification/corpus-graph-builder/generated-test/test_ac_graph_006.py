# hotdocs-criterion: sha256:c55e81dcdc067e6e120def9fe2a41276b3f96a359d02c65dae9399a401e6f031
import os
from pathlib import Path

import corpus_graph_builder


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
        "**R-A-001** — The component MUST do one thing.\n",
    )
    _write(
        comp_dir / "acceptance" / "AC-A-001.md",
        "# AC-A-001\n"
        "\n"
        "Covers: R-A-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a thing\n"
        "When it runs\n"
        "Then it does one thing\n"
        "```\n",
    )


def _snapshot(repo_root):
    result = {}
    for dirpath, _dirnames, filenames in os.walk(repo_root):
        for name in filenames:
            full = Path(dirpath) / name
            rel = full.relative_to(repo_root).as_posix()
            result[rel] = full.read_bytes()
    return result


def _diff(before, after):
    added = sorted(set(after) - set(before))
    removed = sorted(set(before) - set(after))
    changed = sorted(k for k in set(before) & set(after) if before[k] != after[k])
    return added, removed, changed


def test_ac_graph_006_only_output_file_is_corpus_graph_json(tmp_path):
    repo_root = tmp_path
    _build_corpus(repo_root)

    before = _snapshot(repo_root)

    graph = corpus_graph_builder.build_corpus_graph(repo_root)

    after_build = _snapshot(repo_root)
    added, removed, changed = _diff(before, after_build)
    assert added == []
    assert changed == []
    assert removed == []

    returned = corpus_graph_builder.write_corpus_graph(graph, repo_root)

    expected = repo_root / "verification" / "corpus-graph.json"
    assert Path(returned).resolve() == expected.resolve()
    assert expected.is_file()

    after_write = _snapshot(repo_root)
    added, removed, changed = _diff(after_build, after_write)
    assert added == ["verification/corpus-graph.json"]
    assert changed == []
    assert removed == []

    assert expected.read_bytes() == graph.to_json_bytes()