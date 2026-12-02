# Library

One module file, `kind_sql.py`, never a package.

```
KIND: str             # "sql"
GATE_VERSION: str     # "kind-sql@1.0.0"
TIMEOUT_SECONDS: int  # 30
class AssetError(Exception)
layout_errors(asset_file: Path) -> list[str]
surface(asset_file: Path) -> dict
provision(repo_root: Path) -> ProvisionResult
asset_runner(asset_file: Path) -> Callable[[str, list], object]
strength_sites(asset_file: Path) -> list[StrengthSite]
apply_site(asset_file: Path, site: StrengthSite) -> None
guidance() -> dict  # {"generator": str, "test_author": str}
```

Implements: `specs/architecture/asset-kinds.md`, `specs/architecture/asset-kind-sql.md`

`surface` returns `{"names": [str, ...]}`. `ProvisionResult` and
`StrengthSite` are plain `dict`s (`interface/data/`). Every path is a
`pathlib.Path`; `asset_file` is read as UTF-8 bytes decoded, with no
newline translation, and offsets count characters of that text.

## Running duckdb

Every function that runs DuckDB finds it as `shutil.which("duckdb")` at
call time, so it follows `os.environ["PATH"]` as it is then. Each
`duckdb` process runs in a new directory `<dir>`,
`Path(tempfile.mkdtemp()).resolve()`, as its working directory, with the
environment `{"PATH": os.environ.get("PATH", ""), "HOME": str(<dir>)}`
and nothing else; it gets its input as text on standard input, its
stdout and stderr are captured as text, and it is killed after
`TIMEOUT_SECONDS` seconds, the module's constant read at each call
(`provision`'s `INSTALL` after 300 seconds). `<dir>` is removed before
the function returns or raises. A process's **error line** is the first
line of its stderr that is not empty after stripping, stripped. A text
**as SQL string** is `'` + the text with each `'` doubled + `'`; a name
**as SQL name** is `"` + the name with each `"` doubled + `"`.

## The scan

The scan reads the text left to right into tokens, each with its
character offset, and stops at the first unclosed string or comment:

1. Whitespace is skipped.
2. `--` up to (not including) the next `\n`, or the end of the text, is a
   comment token; `/*` through the next `*/` is a comment token, and
   with no `*/` it is an **unclosed comment** at the `/*`.
3. `'` starts a string token ending at the next `'` that is not followed
   by another `'` (`''` inside is a quote); with none it is an
   **unclosed string** at the opening `'`.
4. `"` starts a quoted identifier token ending at the next `"`; with
   none it is an **unclosed string** at the `"`.
5. A name token is `[A-Za-z_][A-Za-z0-9_]*`.
6. A number token is a digit followed by any of `[A-Za-z0-9_.]`.
7. A `;` is a `;` token.
8. Otherwise the longest of `->>` `<=` `>=` `<>` `!=` `:=` `->` `||`
   `::` that starts here is one operator token, else the single
   character is.

A token's line is 1 plus the number of `\n` before its offset. A
**placeholder** is a match of `\{([a-z_][a-z0-9_]*)\}` anywhere in the
text, strings and comments included.

## Statements

The `;` tokens split the text: a statement runs from just after the
previous `;` (or the start) through its `;`. Its **head** is its first
token that is not a comment, and its line is the head's line (the
`;`'s when the head is the `;`). Its **body** is the text from its head
up to, not including, its `;`. A statement is:

- a **view** when its body starts with a match of
  `(?i:CREATE\s+OR\s+REPLACE\s+VIEW)\s+([a-z_][a-z0-9_]*)\s+(?i:AS)\s+`,
  named by the group; its **query** is the body after the match;
- else a **named query** when its body starts with a match of
  `(?i:SELECT|WITH)(?![A-Za-z0-9_])` and one of its comment tokens
  before the head, with trailing whitespace (`\r` included) removed,
  fully matches `--\s*name:\s*([a-z_][a-z0-9_]*)\s*`, the first such
  naming it; its query is the whole body;
- else **unexpected**.

The **structural errors** are, in order: for an unclosed string or
comment only `parse error: line <n>: unclosed string` or
`parse error: line <n>: unclosed comment`, its line; else
`parse error: line <n>: text after the last ;` when a token other than a
comment follows the last `;` (or the text has no `;`), at the first
such token's line; then per statement in order
`line <n>: unexpected statement`, or for a view or named query whose
name an earlier one already has `line <n>: duplicate name <name>`, at
the statement's line. A file that is not UTF-8 has the one structural
error `parse error: not UTF-8`. `surface`, `strength_sites` and `run`
use the structural errors, never DuckDB.

## The run script

`run(name, args)` sends `duckdb -json :memory:` these lines, each
followed by `\n`:

1. `SET extension_directories=[<ext>];`
2. `SET autoinstall_known_extensions=false;`
3. `SET autoload_known_extensions=false;`
4. `LOAD <x>;` for each extension of the lockfile in its order, `<x>` the
   first word of the line.
5. For each table of `tables` in its order, `i` counting from 0, with
   `<t>` its name as SQL name and each `<c>` a column as SQL name:
   `CREATE TABLE <t> (<c> <type>, ...);` then
   `INSERT INTO <t> SELECT * FROM read_json(<f>, format='array', columns={<column as SQL string>: <type as SQL string>, ...});`,
   `<f>` being `<dir>/t<i>.json` as SQL string, a file holding
   `json.dumps(<rows>)`; columns are joined with `, `.
6. Each view's statement text, stripped, in file order, through the
   view `name` (every view when `name` is a named query).
7. `SELECT * FROM <name as SQL name>;` for a view, or the named query's
   statement text, stripped.

Statement texts in 6 and 7 have every placeholder replaced by its
parameter. The **root** is the parent of the nearest ancestor of
`asset_file.resolve()` named `gen`. With a root, `<ext>` is
`str(<root> / ".hotdocs" / "env" / "sql" / "extensions")` as SQL string
and the lockfile is `<root>/environments/sql/extensions.txt` when it is a
file, its lines stripped and blank ones skipped; with none, `<ext>` is
`str(<dir> / "extensions")` as SQL string and there is no lockfile.
