"""Adapter for the ``sql`` asset kind (DuckDB views and named queries)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

KIND = "sql"
GATE_VERSION = "kind-sql@1.0.0"
TIMEOUT_SECONDS = 30


class AssetError(Exception):
    """A failure of the asset or of DuckDB."""


_NEEDS = "sql needs duckdb >= 2.0.0"
_NOT_UTF8 = "parse error: not UTF-8"
_INSTALL_TIMEOUT = 300

_OPERATORS = ("->>", "<=", ">=", "<>", "!=", ":=", "->", "||", "::")
_NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_NUMBER_RE = re.compile(r"[0-9][A-Za-z0-9_.]*")
_PLACEHOLDER_RE = re.compile(r"\{([a-z_][a-z0-9_]*)\}")
_VIEW_RE = re.compile(
    r"(?i:CREATE\s+OR\s+REPLACE\s+VIEW)\s+([a-z_][a-z0-9_]*)\s+(?i:AS)\s+"
)
_QUERY_RE = re.compile(r"(?i:SELECT|WITH)(?![A-Za-z0-9_])")
_NAME_COMMENT_RE = re.compile(r"--\s*name:\s*([a-z_][a-z0-9_]*)\s*")
_EXTENSION_RE = re.compile(r"[a-z0-9_]+( FROM community)?")
_SCHEMES = ("http://", "https://", "s3://")

_COMPARE_SWAPS = {
    "=": "<>",
    "<>": "=",
    "!=": "=",
    "<": ">=",
    ">": "<=",
    "<=": ">",
    ">=": "<",
}
_WORD_SWAPS = {"AND": "OR", "OR": "AND", "TRUE": "FALSE", "FALSE": "TRUE"}
_JOIN_KINDS = {
    "LEFT", "RIGHT", "FULL", "INNER", "OUTER", "CROSS", "NATURAL",
    "SEMI", "ANTI", "ASOF", "POSITIONAL",
}
_SIGN_EXCLUDED = {
    "SELECT", "WHERE", "AND", "OR", "NOT", "ON", "WHEN", "THEN", "ELSE",
    "AS", "BY", "IN", "IS", "CASE", "HAVING",
}

_TEST_AUTHOR_GUIDANCE = """Call SQL through the component's own functions as its interface says,
or through the `asset_runner` fixture: `run = asset_runner("<declared
path>")`, then `run("<name>", [params, tables])` with plain JSON
fixtures, comparing the rows with exact expected values. Build every
table a query reads, and for a named query every table the file's views
read, since they all run first; give `{"columns": ..., "rows": []}` for an empty
one. Expect a `sum` of integers, a `DATE` and a `DECIMAL` as strings,
as Running criteria says. Never start
`duckdb` yourself or search the `.sql` text for words: a test that
passes because a word is present checks nothing. Catch failures as
`pytest.raises(Exception, match=...)` on the message."""

_GENERATOR_GUIDANCE = """Write only views (`CREATE OR REPLACE VIEW <name> AS ...;`) and named
queries (`-- name: <name>` on the line before a `SELECT` or `WITH`
query), each ended by `;` on its last line, in an order where each view
reads only earlier ones. No `INSTALL`, `LOAD`, `SET`, `PRAGMA`,
`ATTACH`, `COPY`, `CREATE TABLE` or other statement: extensions and
settings are the Python caller's. No URL in any string. Write values
the caller varies as placeholders such as `{repo_root}`, and keep
every decision (filters, joins, comparisons) in SQL, not in Python
around it."""


# ---------------------------------------------------------------- helpers


def _sql_string(text):
    return "'" + text.replace("'", "''") + "'"


def _sql_name(name):
    return '"' + name.replace('"', '""') + '"'


def _line(text, offset):
    return 1 + text.count("\n", 0, offset)


def _read(asset_file):
    try:
        return Path(asset_file).read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        return None


def _error_line(stderr):
    for line in stderr.splitlines():
        if line.strip():
            return line.strip()
    return ""


def _json_values(text):
    decoder = json.JSONDecoder()
    values = []
    i = 0
    n = len(text)
    while True:
        while i < n and text[i].isspace():
            i += 1
        if i >= n:
            return values
        value, i = decoder.raw_decode(text, i)
        values.append(value)


def _new_dir():
    return Path(tempfile.mkdtemp()).resolve()


def _duckdb(exe, args, input_text, workdir, timeout):
    return subprocess.run(
        [exe, *args],
        input=input_text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=str(workdir),
        env={"PATH": os.environ.get("PATH", ""), "HOME": str(workdir)},
        timeout=timeout,
    )


# ------------------------------------------------------------------- scan


def _scan(text):
    """Return (tokens, unclosed); tokens are (kind, text, offset)."""
    tokens = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c.isspace():
            i += 1
            continue
        if text.startswith("--", i):
            end = text.find("\n", i)
            if end < 0:
                end = n
            tokens.append(("comment", text[i:end], i))
            i = end
            continue
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            if end < 0:
                return tokens, ("comment", i)
            tokens.append(("comment", text[i:end + 2], i))
            i = end + 2
            continue
        if c == "'":
            j = i + 1
            while True:
                end = text.find("'", j)
                if end < 0:
                    return tokens, ("string", i)
                if text.startswith("''", end):
                    j = end + 2
                    continue
                break
            tokens.append(("string", text[i:end + 1], i))
            i = end + 1
            continue
        if c == '"':
            end = text.find('"', i + 1)
            if end < 0:
                return tokens, ("string", i)
            tokens.append(("qident", text[i:end + 1], i))
            i = end + 1
            continue
        m = _NAME_RE.match(text, i)
        if m:
            tokens.append(("name", m.group(0), i))
            i = m.end()
            continue
        m = _NUMBER_RE.match(text, i)
        if m:
            tokens.append(("number", m.group(0), i))
            i = m.end()
            continue
        if c == ";":
            tokens.append((";", c, i))
            i += 1
            continue
        op = c
        for candidate in _OPERATORS:
            if text.startswith(candidate, i):
                op = candidate
                break
        tokens.append(("op", op, i))
        i += len(op)
    return tokens, None


def _statement(text, toks, start):
    semi = toks[-1]
    head = next(t for t in toks if t[0] != "comment")
    body = text[head[2]:semi[2]]
    st = {
        "line": _line(text, head[2]),
        "text": text[start:semi[2] + 1],
        "tokens": toks,
        "kind": None,
        "name": None,
        "query_offset": None,
        "end": semi[2],
        "error": None,
    }
    m = _VIEW_RE.match(body)
    if m:
        st["kind"] = "view"
        st["name"] = m.group(1)
        st["query_offset"] = head[2] + m.end()
        return st
    if _QUERY_RE.match(body):
        for tok in toks:
            if tok is head:
                break
            cm = _NAME_COMMENT_RE.fullmatch(tok[1].rstrip())
            if cm:
                st["kind"] = "query"
                st["name"] = cm.group(1)
                st["query_offset"] = head[2]
                break
    return st


def _analyse(text):
    """Structural errors, statements and tokens of decoded text (or None)."""
    if text is None:
        return {"errors": [_NOT_UTF8], "statements": [], "tokens": [], "unclosed": True}
    tokens, unclosed = _scan(text)
    if unclosed is not None:
        kind, offset = unclosed
        return {
            "errors": [f"parse error: line {_line(text, offset)}: unclosed {kind}"],
            "statements": [],
            "tokens": tokens,
            "unclosed": True,
        }
    errors = []
    statements = []
    current = []
    start = 0
    for tok in tokens:
        current.append(tok)
        if tok[0] == ";":
            statements.append(_statement(text, current, start))
            current = []
            start = tok[2] + 1
    trailing = [t for t in current if t[0] != "comment"]
    if trailing:
        errors.append(
            f"parse error: line {_line(text, trailing[0][2])}: text after the last ;"
        )
    seen = set()
    for st in statements:
        if st["kind"] is None:
            st["error"] = f"line {st['line']}: unexpected statement"
        else:
            if st["name"] in seen:
                st["error"] = f"line {st['line']}: duplicate name {st['name']}"
            seen.add(st["name"])
        if st["error"] is not None:
            errors.append(st["error"])
    return {"errors": errors, "statements": statements, "tokens": tokens, "unclosed": False}


# --------------------------------------------------------- layout_errors


def _duckdb_checks(text, checked):
    """Return (parse messages by statement id, trailing messages)."""
    exe = shutil.which("duckdb")
    if exe is None:
        return {}, [_NEEDS]
    script = "SET autoinstall_known_extensions=false;\nSET autoload_known_extensions=false;\n"
    for st in checked:
        query = text[st["query_offset"]:st["end"]]
        query = _PLACEHOLDER_RE.sub("x", query)
        script += f"SELECT json_serialize_sql({_sql_string(query)}) AS r;\n"
    workdir = _new_dir()
    try:
        try:
            proc = _duckdb(exe, ["-json", ":memory:"], script, workdir, TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            return {}, ["parse error: duckdb check failed"]
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    messages = {}
    try:
        values = _json_values(proc.stdout)
        if len(values) != len(checked):
            raise ValueError("wrong number of results")
        for st, value in zip(checked, values):
            result = value[0]["r"]
            if result["error"]:
                messages[id(st)] = (
                    f"line {st['line']}: parse error: {result['error_message']}"
                )
    except (ValueError, KeyError, IndexError, TypeError):
        return {}, ["parse error: duckdb check failed"]
    return messages, []


def layout_errors(asset_file):
    text = _read(asset_file)
    analysis = _analyse(text)
    if analysis["unclosed"]:
        return list(analysis["errors"])
    statements = analysis["statements"]
    errors = []
    if len(analysis["errors"]) > len([s for s in statements if s["error"]]):
        errors.append(analysis["errors"][0])
    checked = [s for s in statements if s["error"] is None]
    messages, tail = ({}, [])
    if checked:
        messages, tail = _duckdb_checks(text, checked)
    for st in statements:
        if st["error"] is not None:
            errors.append(st["error"])
        elif id(st) in messages:
            errors.append(messages[id(st)])
    errors.extend(tail)
    for tok in analysis["tokens"]:
        if tok[0] != "string":
            continue
        rest = tok[1][1:]
        for scheme in _SCHEMES:
            if rest[:len(scheme)].lower() == scheme:
                errors.append(f"forbidden: {rest[:len(scheme)]}")
    return errors


# ---------------------------------------------------------------- surface


def surface(asset_file):
    analysis = _analyse(_read(asset_file))
    if analysis["errors"]:
        return {"names": []}
    return {"names": sorted(st["name"] for st in analysis["statements"])}


# -------------------------------------------------------------- provision


def provision(repo_root):
    repo_root = Path(repo_root)
    lockfile = repo_root / "environments" / "sql" / "extensions.txt"
    sha = None
    if lockfile.is_file():
        sha = "sha256:" + hashlib.sha256(lockfile.read_bytes()).hexdigest()

    def fail(reason):
        return {
            "ok": False,
            "reason": reason,
            "versions": {},
            "lockfile_sha256": sha,
            "interpreter": None,
        }

    exe = shutil.which("duckdb")
    if exe is None:
        return fail(_NEEDS)
    workdir = _new_dir()
    try:
        try:
            proc = _duckdb(exe, ["--version"], "", workdir, TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            return fail("sql environment: duckdb --version failed")
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    if proc.returncode != 0:
        return fail("sql environment: duckdb --version failed")
    printed = proc.stdout.strip()
    words = printed.split()
    version = words[0] if words else ""
    if version.startswith("v"):
        version = version[1:]
    m = re.match(r"(\d+)\.(\d+)\.(\d+)", version)
    if m and (int(m.group(1)), int(m.group(2)), int(m.group(3))) < (2, 0, 0):
        return fail(_NEEDS)
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        return fail(f"sql environment: duckdb --version printed {printed}")

    if sha is not None:
        lines = [
            line.strip()
            for line in lockfile.read_bytes().decode("utf-8").splitlines()
            if line.strip()
        ]
        for line in lines:
            if not _EXTENSION_RE.fullmatch(line):
                return fail(f"sql environment: install {line} failed: not an extension")
        if lines:
            ext = repo_root.resolve() / ".hotdocs" / "env" / "sql" / "extensions"
            ext.mkdir(parents=True, exist_ok=True)
            for line in lines:
                script = (
                    f"SET extension_directories=[{_sql_string(str(ext))}];\n"
                    f"INSTALL {line};\n"
                )
                workdir = _new_dir()
                try:
                    try:
                        proc = _duckdb(exe, [":memory:"], script, workdir, _INSTALL_TIMEOUT)
                    except subprocess.TimeoutExpired:
                        return fail(
                            f"sql environment: install {line} failed: "
                            f"timed out after {_INSTALL_TIMEOUT} seconds"
                        )
                finally:
                    shutil.rmtree(workdir, ignore_errors=True)
                if proc.returncode != 0:
                    return fail(
                        f"sql environment: install {line} failed: {_error_line(proc.stderr)}"
                    )

    return {
        "ok": True,
        "reason": "",
        "versions": {"duckdb": version},
        "lockfile_sha256": sha,
        "interpreter": None,
    }


# ----------------------------------------------------------- asset_runner


def _value_type(value):
    if isinstance(value, bool):
        return "BOOLEAN"
    if isinstance(value, int):
        return "BIGINT"
    if isinstance(value, float):
        return "DOUBLE"
    if isinstance(value, str):
        return "VARCHAR"
    return "JSON"


def _table_specs(tables):
    specs = []
    for table, value in tables.items():
        if isinstance(value, dict):
            columns = list(value["columns"].items())
            rows = value["rows"]
        else:
            rows = value
            if not rows:
                raise AssetError(f"no rows for {table}; give columns")
            keys = list(rows[0].keys())
            for row in rows:
                if set(row.keys()) != set(keys):
                    raise AssetError(f"rows of {table} differ in keys")
            columns = []
            for key in keys:
                types = {_value_type(row[key]) for row in rows if row[key] is not None}
                if len(types) > 1:
                    raise AssetError(f"mixed types in {table}.{key}")
                columns.append((key, types.pop() if types else "VARCHAR"))
        specs.append((table, columns, rows))
    return specs


def _root(asset_file):
    for parent in Path(asset_file).resolve().parents:
        if parent.name == "gen":
            return parent.parent
    return None


def asset_runner(asset_file):
    path = Path(asset_file)

    def run(name, args):
        text = _read(path)
        analysis = _analyse(text)
        if analysis["errors"]:
            raise AssetError(f"invalid layout: {analysis['errors'][0]}")
        statements = analysis["statements"]
        target = next((st for st in statements if st["name"] == name), None)
        if target is None:
            raise AssetError(f"no entry {name}")
        params = args[0] if len(args) > 0 else {}
        tables = args[1] if len(args) > 1 else {}
        for m in _PLACEHOLDER_RE.finditer(text):
            if m.group(1) not in params:
                raise AssetError(f"missing parameter {m.group(1)}")
        specs = _table_specs(tables)
        exe = shutil.which("duckdb")
        if exe is None:
            raise AssetError(_NEEDS)

        def fill(statement_text):
            return _PLACEHOLDER_RE.sub(
                lambda m: str(params[m.group(1)]), statement_text.strip()
            )

        root = _root(path)
        workdir = _new_dir()
        try:
            extensions = []
            if root is not None:
                ext = root / ".hotdocs" / "env" / "sql" / "extensions"
                lockfile = root / "environments" / "sql" / "extensions.txt"
                if lockfile.is_file():
                    extensions = [
                        line.strip()
                        for line in lockfile.read_bytes().decode("utf-8").splitlines()
                        if line.strip()
                    ]
            else:
                ext = workdir / "extensions"
            lines = [
                f"SET extension_directories=[{_sql_string(str(ext))}];",
                "SET autoinstall_known_extensions=false;",
                "SET autoload_known_extensions=false;",
            ]
            for extension in extensions:
                lines.append(f"LOAD {extension.split()[0]};")
            for i, (table, columns, rows) in enumerate(specs):
                data = workdir / f"t{i}.json"
                data.write_text(json.dumps(rows), encoding="utf-8")
                column_defs = ", ".join(f"{_sql_name(c)} {t}" for c, t in columns)
                column_map = ", ".join(
                    f"{_sql_string(c)}: {_sql_string(t)}" for c, t in columns
                )
                lines.append(f"CREATE TABLE {_sql_name(table)} ({column_defs});")
                lines.append(
                    f"INSERT INTO {_sql_name(table)} SELECT * FROM "
                    f"read_json({_sql_string(str(data))}, format='array', "
                    f"columns={{{column_map}}});"
                )
            for st in statements:
                if st["kind"] == "view":
                    lines.append(fill(st["text"]))
                    if st is target:
                        break
            if target["kind"] == "view":
                lines.append(f"SELECT * FROM {_sql_name(name)};")
            else:
                lines.append(fill(target["text"]))
            script = "".join(line + "\n" for line in lines)
            try:
                proc = _duckdb(exe, ["-json", ":memory:"], script, workdir, TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired:
                raise AssetError(f"timed out after {TIMEOUT_SECONDS} seconds") from None
        finally:
            shutil.rmtree(workdir, ignore_errors=True)
        if proc.returncode != 0:
            raise AssetError(_error_line(proc.stderr))
        values = _json_values(proc.stdout)
        if not values:
            raise AssetError("duckdb printed no result")
        rows = values[-1]
        if target["kind"] == "view":
            rows = sorted(rows, key=lambda row: json.dumps(row, sort_keys=True))
        return rows

    return run


# --------------------------------------------------------------- strength


def _is_name(tok, word):
    return tok is not None and tok[0] == "name" and tok[1].upper() == word


def _signable(prev):
    if prev[0] in ("number", "qident"):
        return True
    if prev[0] == "op":
        return prev[1] in (")", "]")
    return prev[0] == "name" and prev[1].upper() not in _SIGN_EXCLUDED


def _swap(text, tok, prev, nxt):
    kind, word, offset = tok
    if kind == "op":
        if word in _COMPARE_SWAPS:
            return _COMPARE_SWAPS[word]
        if word in ("+", "-") and prev is not None and _signable(prev):
            return "-" if word == "+" else "+"
        return None
    if kind == "number":
        if word.isdigit() and text[offset - 1:offset] != ".":
            return str(int(word) + 1)
        return None
    if kind != "name":
        return None
    up = word.upper()
    if up in _WORD_SWAPS:
        swap = _WORD_SWAPS[up]
    elif up in ("MIN", "MAX") and nxt is not None and nxt[0] == "op" and nxt[1] == "(":
        swap = "MAX" if up == "MIN" else "MIN"
    elif up in ("NOT", "DISTINCT"):
        swap = ""
    elif up == "NULL" and _is_name(prev, "IS"):
        swap = "NOT NULL"
    elif up == "LEFT" and _is_name(nxt, "JOIN"):
        swap = ""
    elif up == "JOIN" and not (
        prev is not None and prev[0] == "name" and prev[1].upper() in _JOIN_KINDS
    ):
        swap = "LEFT JOIN"
    else:
        return None
    return swap.lower() if word == word.lower() else swap


def strength_sites(asset_file):
    text = _read(asset_file)
    analysis = _analyse(text)
    if analysis["errors"]:
        return []
    sites = []
    for st in analysis["statements"]:
        toks = [
            t
            for t in st["tokens"]
            if t[0] != "comment" and st["query_offset"] <= t[2] < st["end"]
        ]
        for i, tok in enumerate(toks):
            prev = toks[i - 1] if i > 0 else None
            nxt = toks[i + 1] if i + 1 < len(toks) else None
            swap = _swap(text, tok, prev, nxt)
            if swap is None:
                continue
            shown = swap if swap else "(removed)"
            sites.append(
                {
                    "description": f"{_line(text, tok[2])}: {tok[1]} -> {shown}",
                    "offset": tok[2],
                    "token": tok[1],
                    "swap": swap,
                }
            )
    return sites


def apply_site(asset_file, site):
    path = Path(asset_file)
    text = path.read_bytes().decode("utf-8")
    offset = site["offset"]
    token = site["token"]
    if text[offset:offset + len(token)] != token:
        raise ValueError(f"site does not match the file at offset {offset}")
    new_text = text[:offset] + site["swap"] + text[offset + len(token):]
    path.write_bytes(new_text.encode("utf-8"))


# --------------------------------------------------------------- guidance


def guidance():
    return {"generator": _GENERATOR_GUIDANCE, "test_author": _TEST_AUTHOR_GUIDANCE}
