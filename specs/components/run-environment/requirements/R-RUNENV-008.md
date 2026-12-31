# R-RUNENV-008

**R-RUNENV-008** — Shared fixtures (`D452`). When
  `<repo_root>/specs/components/<slug>/acceptance/fixtures/` holds a
  `*.py` file, `prepare` MUST, after provisioning succeeds, write
  `<plugin_dir>/hotdocs_fixtures/` holding an empty `__init__.py` and a
  byte-for-byte copy of each `*.py` file directly in that directory, and
  then import each as `hotdocs_fixtures.<name>`, by sorted file name, in
  one subprocess `<interpreter> -B` with `PYTHONPATH` `plugin_dir`
  and `HOTDOCS_CONTAINED` `1`, started as `containment().prefix()`
  followed by that command, like every other run (`D469`), so no `__pycache__` is written and the package holds exactly
  those files. When an import raises, the report is `ok` false,
  its `failure_message` exactly
  `fixture specs/components/<slug>/acceptance/fixtures/<name>.py failed to import: <ExceptionType>: <message>`
  for the first that raised, `<ExceptionType>` the class `__name__` and
  `<message>` its `str()`, so a fixture that does not parse is reported
  as a `SyntaxError`. Before any import, a fixture whose name is not a
  Python identifier (`str.isidentifier`) makes the report `ok` false
  with `failure_message`
  `fixture specs/components/<slug>/acceptance/fixtures/<name>.py: name is not an identifier`. With no such file, no package is written and
  no subprocess runs. `prepare_capability` never writes one.
