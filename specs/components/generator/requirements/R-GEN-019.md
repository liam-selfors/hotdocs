# R-GEN-019

**R-GEN-019** — The prompt MUST always
  instruct the candidate that any value read from a dependency call —
  including the dependency function's own top-level return value, not
  only values nested within it — MUST use dual dict-or-attribute
  access, never a bare `.attr` access alone: a dependency may return
  either a dict or an object (`D139`). The instruction stands in the
  prompt's fixed instructions, before its first `## SPEC` line, and holds
  the exact words `top-level return value` and
  `dual dict-or-attribute access`.
