# hotdocs-criterion: sha256:e4db84507485a52c0bbe85e84770fcd8d1fa1b69df74d33815e12d7489fbc784
import duckdb
import pytest

import graph_query_engine


def _fm(lines):
    return "---\n" + "".join(line + "\n" for line in lines) + "---\n"


def _write(repo_root, rel, text):
    path = repo_root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def _fixture_files(bar_tail):
    files = {}
    files["specs/components/foo/component.md"] = (
        _fm([
            "id: comp-foo",
            "title: Foo",
            "status: draft",
            "owners: [team]",
            "depends_on: [comp-bar]",
            "realizes: [P-X]",
            "uses_var: [VAR-X]",
            "depends_on_guarantees: [G-BAR-001]",
        ])
        + "\n# Foo\n\none two three\n"
    )
    files["specs/components/bar/component.md"] = (
        _fm([
            "id: comp-bar",
            "title: Bar",
            "status: draft",
            "owners: [team]",
            "realizes: [P-X]",
        ])
        + "\n# Bar\n"
        + bar_tail
    )
    files["specs/components/foo/requirements/R-FOO-001.md"] = "# R-FOO-001\n\nfoo MUST work.\n"
    files["specs/components/foo/requirements/R-FOO-002.md"] = "# R-FOO-002\n\nfoo MUST stop.\n"
    files["specs/components/foo/acceptance/AC-FOO-001.md"] = (
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n"
    )
    files["specs/components/foo/interface/guarantees/G-FOO-001.md"] = (
        "# G-FOO-001\n\nfoo never fails.\n"
    )
    files["specs/product/x.md"] = (
        _fm(["id: P-X", "title: X", "status: draft", "owners: [team]"])
        + "\n# X\n\n### CS-X-001\nCovers: P-X\n\n### CS-X-002\nCovers: P-X\n"
    )
    files["specs/vars/x.md"] = (
        _fm(["id: VAR-X", "title: V", "status: draft", "owners: [team]"]) + "\n# V\n"
    )
    files["specs/decisions/D1.md"] = (
        _fm([
            "id: D1",
            "title: One",
            "status: ratified",
            "owners: [team]",
            "last_ratified_commit: 0000000",
        ])
        + "\n# D1\n"
    )
    files["specs/decisions/D2.md"] = (
        _fm([
            "id: D2",
            "title: Two",
            "status: draft",
            "owners: [team]",
            "supersedes: D1",
            "builds_on: [D1]",
        ])
        + "\n# D2\n"
    )
    for d in ("specs/product", "specs/vars", "specs/decisions"):
        files[d + "/README.md"] = "# Readme\n\nNotes.\n"
    return files


BAR_PURPOSE_LAST = "\n## Purpose\n\nBar holds data.\n"
BAR_PURPOSE_THEN_SCOPE = "\n## Purpose\n\nBar holds data.\n\n## Scope\n\nNone.\n"


@pytest.mark.parametrize(
    "bar_tail",
    [BAR_PURPOSE_LAST, BAR_PURPOSE_THEN_SCOPE],
    ids=["purpose-last-section", "purpose-then-scope"],
)
def test_ac_gqe_019_component_context_purpose(tmp_path, bar_tail):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    for rel, text in _fixture_files(bar_tail).items():
        _write(repo_root, rel, text)

    # Sanity: bar's component.md ends with exactly one newline.
    bar_text = (repo_root / "specs/components/bar/component.md").read_text(encoding="utf-8")
    assert bar_text.endswith("\n") and not bar_text.endswith("\n\n")

    con = duckdb.connect()
    try:
        graph_query_engine.load_views(con, repo_root)
        rows = con.execute(
            "SELECT component_id, purpose FROM component_context WHERE component_id = ?",
            ["comp-bar"],
        ).fetchall()
    finally:
        con.close()

    assert len(rows) == 1, rows
    assert rows[0][1] == "Bar holds data.\n"