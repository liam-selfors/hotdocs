"""Graph Query Engine: loads the eight shared DuckDB views from sql/views.sql."""

import json
import re
from pathlib import Path

import yaml

_FRONTMATTER_CALL = re.compile(r"read_yaml_frontmatter\('([^']*)', filename:=true\)")

_VIEW_HEAD = re.compile(
    r"(?i:CREATE\s+OR\s+REPLACE\s+VIEW)\s+([a-z_][a-z0-9_]*)(?![A-Za-z0-9_])"
)
_QUERY_HEAD = re.compile(r"(?i:SELECT|WITH)(?![A-Za-z0-9_])")
_NAME_COMMENT = re.compile(r"-- name: ([a-z_][a-z0-9_]*)")

_EMPTY_FRONTMATTER = (
    "(SELECT NULL::VARCHAR AS id, NULL::VARCHAR AS title, "
    "NULL::VARCHAR AS status, NULL::VARCHAR AS filename WHERE false)"
)

_EMPTY_PROVENANCE = """CREATE OR REPLACE VIEW component_provenance AS
SELECT
  NULL::VARCHAR AS component_id,
  NULL::VARCHAR AS component_id_1,
  NULL::VARCHAR AS spec_bundle_hash,
  NULL::STRUCT(passed BOOLEAN) AS verification_report,
  NULL::STRUCT(passed BOOLEAN) AS license_scan,
  NULL::STRUCT(passed BOOLEAN) AS secret_scan,
  NULL::BOOLEAN AS provenance_hit,
  NULL::VARCHAR AS filename
WHERE false"""


def _line(text, pos):
    return text.count("\n", 0, pos) + 1


def _sql_string(value):
    return "'" + value.replace("'", "''") + "'"


def split_sql(text):
    statements = []
    start = 0
    head = None
    comments = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if text.startswith("--", i):
            end = text.find("\n", i)
            if end == -1:
                end = n
            if head is None:
                comments.append(text[i:end])
            i = end
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            if end == -1:
                raise ValueError(f"line {_line(text, i)}: unclosed comment")
            i = end + 2
        elif c == "'":
            if head is None:
                head = i
            j = i + 1
            while True:
                k = text.find("'", j)
                if k == -1:
                    raise ValueError(f"line {_line(text, i)}: unclosed string")
                if text.startswith("''", k):
                    j = k + 2
                    continue
                break
            i = k + 1
        elif c == '"':
            if head is None:
                head = i
            k = text.find('"', i + 1)
            if k == -1:
                raise ValueError(f"line {_line(text, i)}: unclosed quoted identifier")
            i = k + 1
        elif c == ";":
            if head is None:
                head = i
            statements.append(_classify(text, start, head, i, comments))
            start = i + 1
            head = None
            comments = []
            i += 1
        elif c.isspace():
            i += 1
        else:
            if head is None:
                head = i
            i += 1
    if head is not None:
        raise ValueError(f"line {_line(text, head)}: text after the last ;")
    return statements


def _classify(text, start, head, semi, comments):
    sql = text[start:semi + 1]
    body = text[head:semi + 1]
    m = _VIEW_HEAD.match(body)
    if m:
        return {"form": "view", "name": m.group(1), "sql": sql}
    if _QUERY_HEAD.match(body):
        for comment in comments:
            nm = _NAME_COMMENT.fullmatch(comment)
            if nm:
                return {"form": "query", "name": nm.group(1), "sql": sql}
    raise ValueError(f"line {_line(text, head)}: unexpected statement")


def _no_null(t):
    if isinstance(t, dict):
        return {k: _no_null(v) for k, v in t.items()}
    if isinstance(t, list):
        return [_no_null(v) for v in t]
    return "VARCHAR" if t == "NULL" else t


def _frontmatter_relation(con, pattern):
    files = con.execute(
        f"SELECT file FROM glob({_sql_string(pattern)}) ORDER BY file"
    ).fetchall()
    rows = []
    for (path,) in files:
        text = Path(path).read_text(encoding="utf-8")
        if not text.startswith("---\n"):
            continue
        lines = text[4:].split("\n")
        if "---" not in lines:
            continue
        fm = "\n".join(lines[:lines.index("---")])
        try:
            data = yaml.safe_load(fm)
        except yaml.YAMLError:
            continue
        if not isinstance(data, dict):
            continue
        row = {str(k): v for k, v in data.items() if str(k) != "filename"}
        row["filename"] = path
        rows.append(row)
    if not rows:
        return _EMPTY_FRONTMATTER
    payload = json.dumps(rows, default=str, ensure_ascii=False)
    structure = json.loads(
        con.execute("SELECT json_structure(?::JSON)", [payload]).fetchone()[0]
    )[0]
    structure["filename"] = structure.pop("filename")
    structure = _no_null(structure)
    shape = json.dumps([structure], ensure_ascii=False)
    return (
        f"(SELECT unnest(from_json({_sql_string(payload)}, "
        f"{_sql_string(shape)}), recursive := true))"
    )


def load_views(con, repo_root):
    text = (Path(__file__).parent / "sql" / "views.sql").read_text(encoding="utf-8")
    root = str(repo_root)
    for stmt in split_sql(text):
        sql = stmt["sql"].replace("{repo_root}", root)
        sql = _FRONTMATTER_CALL.sub(
            lambda m: _frontmatter_relation(con, m.group(1)), sql
        )
        if stmt["name"] == "component_provenance" and not con.execute(
            "SELECT file FROM glob("
            + _sql_string(f"{root}/verification/*/.provenance.json")
            + ")"
        ).fetchall():
            sql = _EMPTY_PROVENANCE
        con.execute(sql)
