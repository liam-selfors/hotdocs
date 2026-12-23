# R-PROBE-010

**R-PROBE-010** — Shared fixtures (`D452`). When the bundle's
  `fixtures` (read with dual dict-or-attribute access, `{}` when
  absent) is not empty, the stub run's directory MUST also hold
  `hotdocs_fixtures/`, with an empty `__init__.py` and `<name>.py`
  holding each fixture's text exactly. `R-PROBE-003` never reports an
  import whose first dotted part is `hotdocs_fixtures` while `fixtures`
  is not empty, and reports one as usual when it is empty.
