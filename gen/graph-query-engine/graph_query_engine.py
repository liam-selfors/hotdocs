"""Graph Query Engine: the eight shared DuckDB views over the spec corpus."""

import re
from pathlib import Path

_VIEW_RE = re.compile(
    r"(?i:CREATE)\s+(?i:OR)\s+(?i:REPLACE)\s+(?i:VIEW)\s+([a-z_][a-z0-9_]*)(?![A-Za-z0-9_])"
)
_QUERY_RE = re.compile(r"(?i:SELECT|WITH)(?![A-Za-z0-9_])")
_NAME_COMMENT_RE = re.compile(r"-- name: ([a-z_][a-z0-9_]*)")

_YAML_CALL_RE = re.compile(r"read_yaml_frontmatter\('((?:[^']|'')*)', filename:=true\)")
_JSON_GLOB_RE = re.compile(r"read_json\('((?:[^']|'')*)'")

_EMPTY_FRONTMATTER = (
    "(SELECT NULL::VARCHAR AS id, NULL::VARCHAR AS title, "
    "NULL::VARCHAR AS status, NULL::VARCHAR AS filename WHERE false)"
)

_EMPTY_PROVENANCE = (
    "CREATE OR REPLACE VIEW component_provenance AS\n"
    "SELECT\n"
    "  NULL::VARCHAR AS component_id,\n"
    "  NULL::VARCHAR AS spec_bundle_hash,\n"
    "  NULL::STRUCT(status VARCHAR) AS verification_report,\n"
    "  NULL::STRUCT(status VARCHAR) AS license_scan,\n"
    "  NULL::STRUCT(status VARCHAR) AS secret_scan,\n"
    "  NULL::BOOLEAN AS provenance_hit\n"
    "WHERE false;"
)


def _line(text, pos):
    return text.count("\n", 0, pos) + 1


def _statement(text, start, end, head, comments):
    sql = text[start:end]
    m = _VIEW_RE.match(text, head)
    if m:
        return {"form": "view", "name": m.group(1), "sql": sql}
    if _QUERY_RE.match(text, head):
        for c in comments:
            nm = _NAME_COMMENT_RE.fullmatch(c)
            if nm:
                return {"form": "query", "name": nm.group(1), "sql": sql}
    raise ValueError(f"line {_line(text, head)}: unexpected statement")


def split_sql(text):
    out = []
    start = 0
    head = None
    comments = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if text.startswith("--", i):
            j = text.find("\n", i)
            if j == -1:
                j = n
            if head is None:
                comments.append(text[i:j])
            i = j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            if j == -1:
                raise ValueError(f"line {_line(text, i)}: unclosed comment")
            i = j + 2
        elif ch == "'":
            j = i + 1
            while True:
                k = text.find("'", j)
                if k == -1:
                    raise ValueError(f"line {_line(text, i)}: unclosed string")
                if text.startswith("''", k):
                    j = k + 2
                    continue
                break
            if head is None:
                head = i
            i = k + 1
        elif ch == '"':
            k = text.find('"', i + 1)
            if k == -1:
                raise ValueError(f"line {_line(text, i)}: unclosed quoted identifier")
            if head is None:
                head = i
            i = k + 1
        elif ch == ";":
            if head is None:
                head = i
            out.append(_statement(text, start, i + 1, head, comments))
            start = i + 1
            head = None
            comments = []
            i += 1
        else:
            if head is None and not ch.isspace():
                head = i
            i += 1
    if head is not None:
        raise ValueError(f"line {_line(text, head)}: text after the last ;")
    return out


def _glob_count(con, literal):
    return con.execute(f"SELECT count(*) FROM glob('{literal}')").fetchone()[0]


def load_views(con, repo_root):
    text = (Path(__file__).parent / "sql" / "views.sql").read_text(encoding="utf-8")
    root = str(repo_root)
    for stmt in split_sql(text):
        sql = stmt["sql"].replace("{repo_root}", root)

        def _sub(m):
            if _glob_count(con, m.group(1)) == 0:
                return _EMPTY_FRONTMATTER
            return m.group(0)

        sql = _YAML_CALL_RE.sub(_sub, sql)
        if stmt["name"] == "component_provenance":
            if _glob_count(con, _JSON_GLOB_RE.search(sql).group(1)) == 0:
                sql = _EMPTY_PROVENANCE
        con.execute(sql)
