# R-UPLINK-005

**R-UPLINK-005** — `shim_path(qualified_id)` MUST return
  `gen/<name>--<slug>/<name_>__<slug_>.py` for a well-formed qualified
  id (`interface/library.md`) and raise `ValueError` for any other
  string. `shim_source(name, distribution, slug)` MUST return exactly
  the shim file `specs/architecture/upstream-projects.md` shows under
  "The shim", ending with one newline after its last line, with:

  - `<name>`, `<distribution>`, `<slug>` in the three comment lines and
    in `"gen" / "<slug>"` written as they are, and `<slug_>` as the
    slug with each `-` replaced by `_`;
  - `<distribution as a Python string literal>` being
    `json.dumps(distribution)`;
  - the `ImportError` message literal being `json.dumps` of
    `<name>:comp-<slug> needs <distribution> installed, with one hotdocs.projects entry point`.

  The text holds no path of this machine, no version and no date, so
  the same arguments give the same bytes everywhere.
