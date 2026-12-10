"""Graph Query Engine: the eight shared DuckDB views over the spec corpus."""

import json
import re
from pathlib import Path

import yaml

_VIEW = re.compile(r"(?i:CREATE\s+OR\s+REPLACE\s+VIEW)\s+([a-z_][a-z0-9_]*)")
_QUERY = re.compile(r"(?i:SELECT|WITH)(?![A-Za-z0-9_])")
_NAME = re.compile(r"-- name: ([a-z_][a-z0-9_]*)")
_FRONTMATTER_CALL = re.compile(r"read_yaml_frontmatter\('([^']*)', filename:=true\)")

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


def _line(text, offset):
    return text.count("\n", 0, offset) + 1


def _statement(text, start, head, comments, end):
    body = text[head:end]
    sql = text[start:end]
    m = _VIEW.match(body)
    if m:
        return {"form": "view", "name": m.group(1), "sql": sql}
    if _QUERY.match(body):
        for comment in comments:
            nm = _NAME.fullmatch(comment)
            if nm:
                return {"form": "query", "name": nm.group(1), "sql": sql}
    raise ValueError(f"statement of neither form at line {_line(text, head)}")


def split_sql(text):
    statements = []
    n = len(text)
    start = 0
    i = 0
    head = None
    comments = []
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        if text.startswith("--", i):
            end = text.find("\n", i)
            if end == -1:
                end = n
            if head is None:
                comments.append(text[i:end])
            i = end
            continue
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            if end == -1:
                raise ValueError(f"unclosed comment at line {_line(text, i)}")
            i = end + 2
            continue
        if head is None:
            head = i
        if ch == "'":
            j = i + 1
            while True:
                j = text.find("'", j)
                if j == -1:
                    raise ValueError(f"unclosed string at line {_line(text, i)}")
                if text.startswith("''", j):
                    j += 2
                    continue
                break
            i = j + 1
            continue
        if ch == '"':
            j = text.find('"', i + 1)
            if j == -1:
                raise ValueError(
                    f"unclosed quoted identifier at line {_line(text, i)}"
                )
            i = j + 1
            continue
        if ch == ";":
            statements.append(_statement(text, start, head, comments, i + 1))
            start = i + 1
            head = None
            comments = []
        i += 1
    if head is not None:
        raise ValueError(f"text after the last ; at line {_line(text, head)}")
    return statements


def _literal(value):
    return "'" + value.replace("'", "''") + "'"


def _glob(con, pattern):
    rows = con.execute(
        f"SELECT file FROM glob({_literal(pattern)}) ORDER BY file"
    ).fetchall()
    return [row[0] for row in rows]


def _frontmatter(text):
    if not text.startswith("---\n"):
        return None
    lines = text[4:].split("\n")
    for k, line in enumerate(lines):
        if line == "---":
            return "\n".join(lines[:k])
    return None


def _no_null(structure):
    if structure == "NULL":
        return "VARCHAR"
    if isinstance(structure, dict):
        return {k: _no_null(v) for k, v in structure.items()}
    if isinstance(structure, list):
        return [_no_null(v) for v in structure]
    return structure


def _frontmatter_relation(con, pattern):
    rows = []
    for path in _glob(con, pattern):
        fm = _frontmatter(Path(path).read_text(encoding="utf-8"))
        if fm is None:
            continue
        try:
            data = yaml.safe_load(fm)
        except yaml.YAMLError:
            continue
        if not isinstance(data, dict):
            continue
        row = {}
        for key, value in data.items():
            if str(key) != "filename":
                row[str(key)] = value
        row["filename"] = path
        rows.append(row)
    if not rows:
        return _EMPTY_FRONTMATTER
    payload = json.dumps(rows, default=str, ensure_ascii=False)
    merged = json.loads(
        con.execute("SELECT json_structure(?::JSON)", [payload]).fetchone()[0]
    )[0]
    structure = {k: v for k, v in merged.items() if k != "filename"}
    structure["filename"] = merged["filename"]
    structure = _no_null(structure)
    return (
        f"(SELECT unnest(from_json({_literal(payload)}, "
        f"{_literal(json.dumps([structure]))}), recursive := true))"
    )


def load_views(con, repo_root):
    root = str(repo_root)
    text = (Path(__file__).parent / "sql" / "views.sql").read_text(encoding="utf-8")
    for stmt in split_sql(text):
        sql = stmt["sql"].replace("{repo_root}", root)
        if stmt["name"] == "component_provenance" and not _glob(
            con, f"{root}/verification/*/.provenance.json"
        ):
            sql = _EMPTY_PROVENANCE
        sql = _FRONTMATTER_CALL.sub(
            lambda m: _frontmatter_relation(con, m.group(1)), sql
        )
        con.execute(sql)
