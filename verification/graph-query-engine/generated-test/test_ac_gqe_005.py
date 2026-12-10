# hotdocs-criterion: sha256:ee5cf29f0452d778b19a85d6245c477f6f876b603e239e77a7a6ce5c0e6d530d
"""AC-GQE-005: component_provenance rows match each committed .provenance.json exactly."""

import json
from pathlib import Path

import duckdb

import graph_query_engine


FILES = {
    "specs/components/foo/component.md": (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: [comp-bar]\n"
        "realizes: [P-X]\n"
        "uses_var: [VAR-X]\n"
        "depends_on_guarantees: [G-BAR-001]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "one two three\n"
    ),
    "specs/components/bar/component.md": (
        "---\n"
        "id: comp-bar\n"
        "title: Bar\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "---\n"
        "\n"
        "# Bar\n"
    ),
    "specs/components/foo/requirements/R-FOO-001.md": "# R-FOO-001\n\nfoo MUST work.\n",
    "specs/components/foo/requirements/R-FOO-002.md": "# R-FOO-002\n\nfoo MUST stop.\n",
    "specs/components/foo/acceptance/AC-FOO-001.md": (
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n"
    ),
    "specs/components/foo/interface/guarantees/G-FOO-001.md": "# G-FOO-001\n\nfoo never fails.\n",
    "specs/product/x.md": (
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "# X\n"
        "### CS-X-001\n"
        "Covers: P-X\n"
        "### CS-X-002\n"
        "Covers: P-X\n"
    ),
    "specs/vars/x.md": (
        "---\n"
        "id: VAR-X\n"
        "title: V\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "# V\n"
    ),
    "specs/decisions/D1.md": (
        "---\n"
        "id: D1\n"
        "title: One\n"
        "status: ratified\n"
        "owners: [team]\n"
        "last_ratified_commit: 0000000\n"
        "---\n"
        "# D1\n"
    ),
    "specs/decisions/D2.md": (
        "---\n"
        "id: D2\n"
        "title: Two\n"
        "status: draft\n"
        "owners: [team]\n"
        "supersedes: D1\n"
        "builds_on: [D1]\n"
        "---\n"
        "# D2\n"
    ),
    "specs/product/README.md": "# Readme\n\nNotes.\n",
    "specs/vars/README.md": "# Readme\n\nNotes.\n",
    "specs/decisions/README.md": "# Readme\n\nNotes.\n",
}


# Values chosen so DuckDB's JSON auto-detection keeps each one's plain JSON
# type (no timestamp-looking strings, no nulls, no empty lists).
PROVENANCE = {
    "foo": {
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "model": "anthropic:claude-sonnet-5",
        "generator_version": "generator v3",
        "attempts": 2,
        "verification_report": {
            "passed": True,
            "criteria_total": 3,
            "criteria_passed": 3,
        },
        "license_scan": {"passed": True, "findings": ["MIT"]},
        "secret_scan": {"passed": True, "count": 0},
        "provenance_hit": False,
    },
    "bar": {
        "spec_bundle_hash": "sha256:" + "b" * 64,
        "model": "ollama:llama3.1:8b",
        "generator_version": "generator v2",
        "attempts": 1,
        "verification_report": {
            "passed": False,
            "criteria_total": 5,
            "criteria_passed": 4,
        },
        "license_scan": {"passed": False, "findings": ["GPL-3.0", "MIT"]},
        "secret_scan": {"passed": True, "count": 7},
        "provenance_hit": True,
    },
}


def write_corpus(repo_root: Path) -> None:
    for rel, text in FILES.items():
        path = repo_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
    for slug, content in PROVENANCE.items():
        path = repo_root / "verification" / slug / ".provenance.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(content, indent=2) + "\n", encoding="utf-8")


def query_rows(con, sql):
    cur = con.execute(sql)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, row)) for row in cur.fetchall()]


def test_component_provenance_rows_match_their_json_files(tmp_path):
    repo_root = tmp_path
    write_corpus(repo_root)

    con = duckdb.connect()
    graph_query_engine.load_views(con, repo_root)

    rows = query_rows(con, "SELECT * FROM component_provenance")
    by_id = {row["component_id"]: row for row in rows}

    assert sorted(by_id) == ["comp-bar", "comp-foo"]
    assert len(rows) == 2

    for slug in ("foo", "bar"):
        path = repo_root / "verification" / slug / ".provenance.json"
        expected = json.loads(path.read_text(encoding="utf-8"))
        row = dict(by_id["comp-" + slug])

        assert row.pop("component_id") == "comp-" + slug
        filename = row.pop("filename", None)
        if filename is not None:
            assert str(filename).replace("\\", "/").endswith(
                "verification/" + slug + "/.provenance.json"
            )

        assert row == expected