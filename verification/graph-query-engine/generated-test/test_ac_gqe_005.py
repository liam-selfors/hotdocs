# hotdocs-criterion: sha256:ec072ca8b805f95c5d9481f6d580b4d428eddc357b5718084e1c0da470b380ba
"""AC-GQE-005: component_provenance rows match each committed .provenance.json exactly."""

import json

import duckdb

import graph_query_engine


FIXTURE = {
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
        "\n"
        "# X\n"
        "\n"
        "### CS-X-001\n"
        "Covers: P-X\n"
        "\n"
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
        "\n"
        "# V\n"
    ),
    "specs/decisions/D1.md": (
        "---\n"
        "id: D1\n"
        "title: One\n"
        "status: ratified\n"
        "owners: [team]\n"
        "---\n"
        "\n"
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
        "\n"
        "# D2\n"
    ),
    "specs/product/README.md": "# Readme\n\nNotes.\n",
    "specs/vars/README.md": "# Readme\n\nNotes.\n",
    "specs/decisions/README.md": "# Readme\n\nNotes.\n",
}

# Values deliberately avoid date/time-looking strings so auto-detection
# keeps every field a plain JSON-equivalent type.
PROVENANCE = {
    "foo": {
        "spec_bundle_hash": "sha256:aaaa1111",
        "generator_model": "anthropic:model-one",
        "attempt": 2,
        "files": ["foo.py", "helpers.py"],
        "verification_report": {"passed": True, "total": 3, "failed": 0},
        "license_scan": {"ok": True, "findings": 0},
        "secret_scan": {"ok": True, "findings": 0},
        "provenance_hit": False,
    },
    "bar": {
        "spec_bundle_hash": "sha256:bbbb2222",
        "generator_model": "ollama:model-two",
        "attempt": 1,
        "files": ["bar.py", "extra.py"],
        "verification_report": {"passed": False, "total": 5, "failed": 2},
        "license_scan": {"ok": False, "findings": 1},
        "secret_scan": {"ok": True, "findings": 0},
        "provenance_hit": True,
    },
}


def _write(root, rel, text):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def _connect():
    con = duckdb.connect()
    con.execute("INSTALL yaml FROM community")
    con.execute("LOAD yaml")
    return con


def test_component_provenance_rows_match_their_own_json(tmp_path):
    repo_root = tmp_path
    for rel, text in FIXTURE.items():
        _write(repo_root, rel, text)
    for slug, content in PROVENANCE.items():
        _write(
            repo_root,
            "verification/" + slug + "/.provenance.json",
            json.dumps(content, indent=2) + "\n",
        )

    con = _connect()
    graph_query_engine.load_views(con, repo_root)

    result = con.execute("SELECT * FROM component_provenance")
    columns = [d[0] for d in result.description]
    rows = [dict(zip(columns, r)) for r in result.fetchall()]

    by_id = {}
    for row in rows:
        assert row["component_id"] not in by_id, "duplicate row for " + repr(row["component_id"])
        by_id[row["component_id"]] = row

    assert set(by_id) == {"comp-foo", "comp-bar"}

    for slug, content in PROVENANCE.items():
        row = by_id["comp-" + slug]
        for key, expected in content.items():
            assert key in row, "missing passthrough field " + repr(key)
            assert row[key] == expected, (
                "field " + repr(key) + " of comp-" + slug + ": "
                + repr(row[key]) + " != " + repr(expected)
            )


def test_component_provenance_single_component(tmp_path):
    repo_root = tmp_path
    for rel, text in FIXTURE.items():
        _write(repo_root, rel, text)
    content = PROVENANCE["foo"]
    _write(
        repo_root,
        "verification/foo/.provenance.json",
        json.dumps(content) + "\n",
    )

    con = _connect()
    graph_query_engine.load_views(con, repo_root)

    result = con.execute(
        "SELECT * FROM component_provenance WHERE component_id = 'comp-foo'"
    )
    columns = [d[0] for d in result.description]
    rows = [dict(zip(columns, r)) for r in result.fetchall()]

    assert len(rows) == 1
    row = rows[0]
    for key, expected in content.items():
        assert row[key] == expected