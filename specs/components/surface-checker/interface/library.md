# Library

One module file, `surface_checker.py`, never a package.

```
check_surface(component_id: str, repo_root: Path, code_dir: Path | None = None) -> SurfaceReport
GATE_VERSION: str  # "surface-checker@1.2.0"
```

`code_dir` is the candidate's directory, default
`<repo_root>/gen/<slug>/`; `<module>` is the slug with hyphens replaced
by underscores, a `<module>.py` or `<module>/__init__.py` in `code_dir`.
A direct dependency's module is found at
`<repo_root>/gen/<dep-slug>/`, or, for a component whose `component.md`
has `sealed: true`, at `<repo_root>/<source_path>`; a dependency with no
such directory is skipped. Each subprocess that imports the candidate
or a dependency (checks 1 to 3) is the **interpreter** with `PYTHONPATH`
set to the directory holding the module it imports, the current
environment otherwise kept; an adapter's own subprocesses are
`sys.executable`.

## How a check runs

0. **Environment** (`R-SURF-006`): the `python` adapter, found as check
   4 finds an adapter, has its `provision(<repo_root>)` called in a
   subprocess like check 4's surface call, with a 600-second timeout,
   printing the result as JSON. Its `interpreter` is the interpreter.
   Without an adapter, or when `ok` is false, the subprocess fails, or
   it times out, the check gives one `environment` finding and ends;
   the message is `unknown asset kind: python`, the `reason`,
   `python environment: <last non-empty stderr line>`, or
   `python environment: timed out`.
1. **Import**: `R-SURF-001`.
2. **Dependency names** (`R-SURF-002`): uses are read from each file's
   syntax tree, never its text and never by importing the candidate.
   Names are checked against the dependency's real module, in one
   subprocess: `<module>.py` or `<module>/__init__.py` inside
   `<repo_root>/gen/<dep-slug>/`, or inside `<repo_root>/<source_path>`
   for a sealed dependency, with `PYTHONPATH` that directory. A
   dependency with no `component.md` is not sealed.
   - A **use** is an attribute access `<alias>.<name>`. Per scope (the
     innermost function, or the file outside every function),
     `R-SURF-008` says when a name is the dependency: when the scope
     holds `import <module>` or `import <module> as <name>`, also inside
     `try`, or assigns the name from a loading call such as
     `mod = _load_dep(repo_root, 'bar')` or
     `bar = importlib.util.module_from_spec(spec)` (for the module's own
     name no quoted slug is needed), and then whatever else it is
     bound to there (`zed = None` after `except ImportError`); not when
     the scope only binds it to something else. A function that binds it
     nowhere follows the file, and in a file that binds it nowhere the
     dependency's own module name is the dependency.
   - A name the module lacks gives one `dependency_name` finding,
     `<dep-slug> has no <name>, which the candidate uses at <file>:<line>`;
     one it has but its documented interface never mentions gives one
     `dependency_undocumented` finding (`R-SURF-007`), never for a
     dependency with no `.md` file under its `interface/`.
   - `<file>:<line>` is the name's first use: `<file>` relative to
     `code_dir`, with `/`, files compared as such strings, then the
     lowest line. Findings are ordered by dependency in `depends_on`
     order, then by name (`R-SURF-004`).
3. **Command line** (`R-SURF-003`): only for a component whose
   `interface/library.md` has an `Implements:` line naming
   `specs/architecture/cli-conventions.md`; a `main` that prints nothing
   and returns 0 gives one `cli_usage` finding, `exit 0, no usage error line`.

4. **Assets** (`R-SURF-005`): for each asset the component declares,
   in declaration order. The declarations are the `component.md`
   frontmatter line starting `assets:`, an inline list such as
   `assets: [javascript:static/app.js, fake:static/b.js]`: the text
   between `[` and `]` split on `,`, each item stripped, empty items
   dropped, each split at its first `:` into `<kind>` and `<path>`; no
   such line means none. Per asset, the first of these that applies
   gives one `asset_error` finding and ends that asset's check:
   - no adapter (Lookup, `specs/architecture/asset-kinds.md`:
     `<repo_root>/gen/kind-<kind>/kind_<module>.py`, else the same path
     under the tool root, the parent of the nearest directory named
     `gen` above `surface_checker.py`): `unknown asset kind: <kind>`;
   - the adapter's `provision(<repo_root>)`, called once per kind in a
     subprocess like the surface call's below, reports `ok` false:
     `<path>: <reason>`;
   - no file `<code_dir>/<path>`: `<path>: no such asset file`;
   - no `<repo_root>/specs/components/<slug>/interface/assets/<file name>.md`,
     `<file name>` the part of `<path>` after its last `/`:
     `<path>: no interface file interface/assets/<file name>.md`;
   - the surface call fails: a subprocess, `sys.executable` with
     `PYTHONPATH` the adapter's directory and a 60-second timeout, loads
     the adapter by path with `importlib.util.spec_from_file_location`
     and prints `json.dumps(surface(Path(<code_dir>/<path>))["names"])`;
     a non-zero exit gives `<path>: surface failed: <last non-empty
     stderr line>` (an adapter raising `RuntimeError("boom")` gives
     `RuntimeError: boom`), a timeout `<path>: surface failed: timeout`.

   The stated names are read from the interface file's first fenced
   block (from the first line starting with three backticks to the
   next such line): each non-blank line states one name, the last run of
   non-whitespace characters before the line's first `(`, or in the
   whole line when it has no `(` (`D408`); `export function
   filterNodes(nodes, query)` states `filterNodes`, `export const
   LIMIT` states `LIMIT`, `--color-text` states `--color-text`,
   `view nodes(id, kind)` states `nodes`, `$defs/asset` states
   `$defs/asset`. Each distinct stated name not in the printed
   list gives one `asset_name_missing` finding,
   `<path> has no <name>, which its interface states`, sorted by name.
   A provided name not stated gives nothing.

Implements: `specs/architecture/asset-kinds.md`
