# R-UPLINK-006

**R-UPLINK-006** — `check(repo_root)` MUST return the findings below,
  in this order, and never raise `UpstreamError`. `Q` is
  `qualified_dependencies(repo_root)`; a qualified id is **usable**
  when it is well-formed and its `<name>` is a declared upstream's.

  1. `load_upstreams` raises: the one finding `{"file": "hotdocs.toml",
     "message": <the error's str>}`, and nothing else.
  2. No upstream is declared, `Q` is empty and `<repo_root>/gen/` holds
     no directory whose name contains `--`: `[]`, with no process
     started.
  3. For each id of `Q` in order, one finding per file that lists it,
     `file` that file: `<id> is not <upstream>:comp-<slug>` when it is
     not well-formed, else `<id>: hotdocs.toml declares no upstream <name>`
     when its name is not declared.
  4. When at least one upstream is declared, `resolve(repo_root)` is
     called once. If it raises, the one finding `{"file":
     "hotdocs.toml", "message": <the error's str>}` is added and steps
     5 and 6 are skipped.
  5. For each usable id of `Q` in order, when
     `<root>/specs/components/<slug>/component.md` is not a file whose
     frontmatter `id` (read as `R-UPLINK-002` reads frontmatter) is
     `comp-<slug>`, one finding per file that lists it:
     `<id>: <distribution> <version> has no component comp-<slug>`.
  6. For each project component directory `<dir>` under
     `specs/components/` holding a `component.md`, in sorted order, and
     each declared upstream in declaration order whose
     `<root>/specs/components/<dir>/component.md` is a file: `file`
     `specs/components/<dir>/component.md`, message
     `component slug '<dir>' is also a component of upstream <name>`.
  7. Shims. The expected shims are `shim_path(id)` with text
     `shim_source(name, distribution, slug)` for each usable id of `Q`.
     For each expected path in sorted order that is not a file holding
     exactly that text (as UTF-8 bytes): `file` the path, message
     `run hotdocs upstream sync`. Then, for each directory directly
     under `<repo_root>/gen/` whose name contains `--`, in sorted
     order, that is not an expected shim's directory: `file`
     `gen/<name>`, message `run hotdocs upstream sync`.

  `check` writes nothing.
