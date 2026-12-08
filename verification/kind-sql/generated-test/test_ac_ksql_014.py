# hotdocs-criterion: sha256:82840a82a935585fc6ff5427736a150603342ea922d84cbc521633747958133d
import kind_sql


GENERATOR = "\n".join([
    "Write only views (`CREATE OR REPLACE VIEW <name> AS ...;`) and named",
    "queries (`-- name: <name>` on the line before a `SELECT` or `WITH`",
    "query), each ended by `;` on its last line, in an order where each view",
    "reads only earlier ones. No `INSTALL`, `LOAD`, `SET`, `PRAGMA`,",
    "`ATTACH`, `COPY`, `CREATE TABLE` or other statement: extensions and",
    "settings are the Python caller's. No URL in any string. Write values",
    "the caller varies as placeholders such as `{repo_root}`, and keep",
    "every decision (filters, joins, comparisons) in SQL, not in Python",
    "around it.",
])

TEST_AUTHOR = "\n".join([
    "Call SQL through the component's own functions as its interface says,",
    "or through the `asset_runner` fixture: `run = asset_runner(\"<declared",
    "path>\")`, then `run(\"<name>\", [params, tables])` with plain JSON",
    "fixtures, comparing the rows with exact expected values. Build every",
    "table a query reads, and for a named query every table the file's views",
    "read, since they all run first; give `{\"columns\": ..., \"rows\": []}` for an empty",
    "one. Expect a `sum` of integers, a `DATE` and a `DECIMAL` as strings,",
    "as Running criteria says. Never start",
    "`duckdb` yourself or search the `.sql` text for words: a test that",
    "passes because a word is present checks nothing. Catch failures as",
    "`pytest.raises(Exception, match=...)` on the message.",
])


def test_ac_ksql_014_guidance_texts_and_fresh_dicts():
    expected = {"generator": GENERATOR, "test_author": TEST_AUTHOR}

    first = kind_sql.guidance()
    second = kind_sql.guidance()

    assert isinstance(first, dict)
    assert isinstance(second, dict)
    assert set(first.keys()) == {"generator", "test_author"}
    assert set(second.keys()) == {"generator", "test_author"}
    assert first == expected
    assert second == expected

    first["generator"] = "changed"

    assert second["generator"] == GENERATOR
    assert second == expected

    third = kind_sql.guidance()
    assert third == expected