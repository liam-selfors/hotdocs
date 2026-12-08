# Testing graph-query-engine

Tests import the module as `import graph_query_engine` and reach the
views only through `load_views`, on a `duckdb.connect()` connection
after `INSTALL yaml FROM community` and `LOAD yaml`. Never call
`asset_runner("sql/views.sql")`: `nodes`, statement 1, calls
`read_yaml_frontmatter`, and the `sql` environment has no `yaml`
extension, so every view run that way fails. Every corpus is written
under `tmp_path`, never read from the repository
(`specs/architecture/graph-query-engine-fixture.md`).

**The extended corpus.** A test that needs it writes the fixture corpus,
then each file of this literal, copied exactly, with `\n` line endings:

```python
FM = "---\nid: {}\ntitle: {}\nstatus: draft\nowners: [team]\n---\n"
EXTENDED = {
    "specs/components/foo/interface/library.md":
        "# Library\n\nImplements: `specs/architecture/a.md`, `SPEC_GUIDELINES.md`\n",
    "specs/components/foo/testing.md": "# Testing\n\nfixture words\n",
    "specs/components/foo/acceptance/AC-FOO-002.md":
        "# AC-FOO-002\n\nCovers: R-BAR-001\nKind: generated-test\n"
        "Given a much longer criterion text here today\n",
    "specs/components/bar/requirements/R-BAR-001.md": "# R-BAR-001\n\nbar MUST hold.\n",
    "specs/components/bar/interface/library.md": "# Library\n\nbar_api() -> None\n",
    "specs/components/baz/component.md": FM.format("comp-baz", "Baz") + "\n# Baz\n",
    "specs/components/baz/requirements/R-BAZ-001.md": "# R-BAZ-001\n\nbaz MUST run.\n",
    "specs/components/baz/acceptance/AC-BAZ-001.md":
        "# AC-BAZ-001\n\nCovers: R-BAZ-001\nKind: generated-test\n",
    "specs/architecture/a.md": FM.format("arch-a", "A") + "\n# A\n\nalpha beta gamma\n",
    "specs/architecture/b.md": FM.format("arch-b", "B") + "\n# B\n\nnot implemented here at all\n",
    "SPEC_GUIDELINES.md": "# Guide\n\nrules\n",
}
```

**The split text.** A test of `split_sql` copies this literal exactly:

```python
SPLIT_TEXT = (
    "/* header; not a statement */\n"
    "-- name: first\n"
    "SELECT 'a;b' AS \"x;y\", 'it''s;' AS q; -- trailing; comment\n"
    "create or replace view v_1 AS SELECT 1 AS n;\n"
    "-- a note\n"
    "-- name: second\n"
    "WITH t AS (SELECT 2 AS m) SELECT m FROM t;\n"
    "/* end */ -- done\n"
)
```

Compare rows as sets or after sorting; a view's row order is not
specified.
