# Library

One module file, `upstream_linker.py`, never a package.

```
class UpstreamError(Exception)
load_upstreams(repo_root: Path) -> list[dict]
qualified_dependencies(repo_root: Path) -> dict[str, list[str]]
environment_python(repo_root: Path) -> str
resolve(repo_root: Path) -> dict[str, dict]
shim_path(qualified_id: str) -> str
shim_source(name: str, distribution: str, slug: str) -> str
check(repo_root: Path) -> list[dict]
sync(repo_root: Path) -> dict
main(argv: list[str] | None = None) -> int
```

- `load_upstreams`: the declared upstreams, each `{"name": str,
  "distribution": str}`, in file order; `[]` when `hotdocs.toml` does
  not exist or has no `upstream` key (`R-UPLINK-001`).
- `qualified_dependencies`: each `depends_on` entry containing `:`,
  mapped to the `component.md` files that list it, keys in sorted
  order; `depends_on` is read as YAML (`R-UPLINK-002`).
- `environment_python`: the project's python environment's interpreter
  (`R-UPLINK-003`): with a lock, `<repo_root>/.hotdocs/env/python/bin/python`
  unresolved. It never needs `hotdocs.toml`.
- `resolve`: each declared upstream's name mapped to `{"distribution":
  str, "version": str, "root": Path}`, `root` its tool root, in
  declaration order (`R-UPLINK-004`). This is what
  `spec-bundle-assembler` calls.
- `shim_path`, `shim_source`: where a shim lives, relative to
  `repo_root` with `/` separators, and its exact text (`R-UPLINK-005`).
- `check`: what `hotdocs lint` reports, each finding `{"file": str,
  "message": str}`, `file` relative to `repo_root` with `/` separators
  (`R-UPLINK-006`). This is what `spec-linter` calls. It never raises
  `UpstreamError`.
- `sync`: writes the shims; returns `{"written": [str, ...],
  "removed": [str, ...]}`, each a sorted list of paths relative to
  `repo_root` with `/` separators (`R-UPLINK-007`).

Every function takes `repo_root` as a `pathlib.Path` and reads
`<repo_root>/hotdocs.toml` afresh; the module keeps no state between
calls. `UpstreamError`'s `str` is one line, the message a requirement
gives.

A **qualified id** is a string `<name>:comp-<slug>`. It is
**well-formed** when it matches, in full,
`([a-z][a-z0-9]*(?:-[a-z0-9]+)*):comp-([a-z0-9]+(?:-[a-z0-9]+)*)`; its
`<name>` and `<slug>` are the two groups. `<slug_>` is `<slug>` with
each `-` replaced by `_`, and `<name_>` is `<name>` likewise.

`kind-python` is loaded only by `sync`, by path, from
`<repo_root>/gen/kind-python/kind_python.py`, else the same path under
the tool root, the parent of the nearest `gen` directory above this
module's own file (`D199`).

CLI: `interface/cli.md`.

Implements: `specs/architecture/upstream-projects.md`, `specs/architecture/cli-conventions.md`
