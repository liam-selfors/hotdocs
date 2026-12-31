# R-GEN-015

**R-GEN-015** — The model call MUST instruct the candidate to lay out
  its own output as either a flat `<slug_with_underscores>.py` module
  or a `<slug_with_underscores>/` package (with `__init__.py`) directly
  under `gen/<component>/` — never a deeper layout (e.g. a `src/`
  subdirectory) and never a separately-installed distribution (`D46`).
  It names both forms of the real module, e.g. `widget_maker.py` and
  `widget_maker/` for `comp-widget-maker`, with the exact words
  `directly under gen/<slug>/`, `<slug>` filled in (`directly under
  gen/widget-maker/`), and `never a deeper layout`, then each
  declared asset path (`interface/library.md`'s Assets) as a file the
  reply must also write, and says no other non-`.py` file may be written
  (`D343`, `D38`). All of this stands in the prompt's fixed instructions,
  before its first `## SPEC` line.

  Before writing, generator MUST also strip one redundant leading
  `gen/<component>/` or `<component>/` from any returned file path, so
  `<component>/<slug_with_underscores>.py` is written as
  `<slug_with_underscores>.py`. Each path is stripped on its own, before
  `R-GEN-021`'s checks, and a result's `files` holds the stripped paths.
  No other path is rewritten (`D165`).
