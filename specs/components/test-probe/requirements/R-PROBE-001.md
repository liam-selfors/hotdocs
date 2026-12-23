# R-PROBE-001

**R-PROBE-001** — `probe` MUST first `ast.parse` the source. A
  `SyntaxError` gives exactly one finding, `syntax_error` with the
  error's line (`1` when it has none); any other exception `ast.parse` raises (`ValueError`,
  `RecursionError`, `MemoryError`) gives one `syntax_error` finding with
  line `1` and the message `<ExceptionType>: <message>` (`D455`), and `probe` returns at once: no other check and no stub
  run, `tests_run` and `tests_reached` both `0`.
