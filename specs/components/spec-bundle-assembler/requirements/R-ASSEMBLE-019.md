# R-ASSEMBLE-019

**R-ASSEMBLE-019** — Upstream dependencies (`D415`). A `depends_on`
  entry containing `:` is a qualified id `<name>:comp-<slug>`, a
  component of another hotdocs project. A list item in frontmatter may
  be written in single or double quotes, which are no part of the id:
  `["up:comp-foo"]` lists `up:comp-foo`. It is no component of the
  project's corpus: `R-ASSEMBLE-005`'s dependency closure skips it, and
  nothing of the project is read for it. `assemble` and
  `assemble_criterion` MUST read it from the upstream's tool root `U`,
  which is `resolve(repo_root)[<name>]["root"]` of `upstream-linker`'s
  module `upstream_linker`, loaded as `R-ASSEMBLE-015` loads a module
  and only when the target has such an entry; `resolve` is called once
  per call. Each of these raises `PreconditionFailure`, after the lint
  check, with the message shown:

  - `resolve` raises (its `UpstreamError`, any exception): the
    exception's `str`;
  - `resolve`'s result has no `<name>`:
    `<id>: hotdocs.toml declares no upstream <name>`;
  - `U/specs/components/<slug>/component.md` is not a file:
    `<id>: upstream <name> has no component comp-<slug>`.

  The upstream component is then read exactly as a local dependency
  is, with `U` in place of `repo_root` and the `Corpus` that
  `load_corpus(U)` returns in place of the project's, loaded once per
  upstream per call and never linted. Every key is the qualified id as
  written:

  - `dependency_interfaces[<id>]`: its `interface/` content
    (`R-ASSEMBLE-002`), with `R-ASSEMBLE-013`'s types searched among
    the upstream's components only;
  - `dependency_context[<id>]`: its `Purpose` (`R-ASSEMBLE-010`), read
    from that corpus's graph;
  - `dependency_usage[<id>]`: `R-ASSEMBLE-011`'s card, introspected
    from the module under `U/gen/<slug>/`, but naming what the
    project's code loads: the module `<name_>__<slug_>` (each `-` of
    name and slug as `_`) and the directory `gen/<name>--<slug>/`, the
    shim's. When that module cannot be imported here (any exception),
    the card still names the module and directory and lists nothing.
    Importing it MUST write nothing under `U`: bytecode writing is off
    (`sys.dont_write_bytecode`) while it runs and is then put back;
  - in the hash stream (`R-ASSEMBLE-007`): its `component.md` without
    every section but `## Purpose`, every `.md` file under its
    `interface/`, each type file appended, and every file under
    `U/gen/<slug>/` that would count for a local dependency (none under a
    `__pycache__/` directory), each under the path
    `upstream/<name>/<its path relative to U>`. The files under
    `U/gen/<slug>/` count toward `dependency_code`, the rest toward
    `spec`. Nothing under `<repo_root>/gen/<name>--<slug>/` is read or
    hashed.

  Paths are relative to `U`, so an editable checkout and a standard
  install of the same upstream give the same hash.
