# R-VERIFY-004

**R-VERIFY-004** — This component MUST perform the interface drift check:
  every callable `interface/library.md`/`interface/cli.md` documents MUST
  exist in `gen/<component>/` with a matching parameter list; any missing
  callable or parameter mismatch is a hard failure. Public names the
  interface does not document are never drift (`D84`). A callable is
  documented by a line inside a fenced block whose opening fence is
  bare (```` ``` ```` alone, no language): the line starts, in its first
  column, with a name or dotted name followed by `(`, and the parameter
  list is the names up to the matching `)`. A block whose opening fence
  names a language, such as ```` ```python ```` or ```` ```json ````, is
  an example, never documentation (`D387`).

  The report MUST say what drifted (`D445`): `interface_drift_findings`
  is one string per documented callable that is missing or does not
  match, in the order documented (`library.md`, then `cli.md`), each
  distinct string once, and `interface_drift` is `true` exactly when it
  is not empty. `<params>` and `<generated>` are parameter names, in
  order, joined by `, `, without defaults, annotations, `*` or `/`;
  `<file>` is the module file `verify` loaded, relative to `repo_root`:

  - `<name>(<params>) is documented, but <file> defines <name>(<generated>)`
    for a parameter mismatch;
  - `<name>(<params>) is documented, but <file> does not define it` for a
    missing one;
  - `<name>(<params>) is documented, but <name> in <file> has no readable signature`
    when `inspect.signature` raises.

  When the module cannot be loaded, the one finding is
  `<file> could not be loaded: <the exception's class name>`, `<file>`
  the `<module>.py` that was expected when neither it nor the package
  exists. A sealed component whose `source_path` directory is missing has
  the one finding `<source_path> does not exist`.
