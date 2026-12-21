# R-GEN-012

**R-GEN-012** — The model call MAY optionally receive `retry_feedback` —
  a list of strings a **caller** supplies about a prior attempt. When
  present, it MUST be its own distinct context section, never merged with
  the `SpecBundle`'s fields.

  `retry_feedback` holds **only** the `R-id`s that failed and
  `generation-loop`'s drift lines, `interface drift: <finding>` (`D445`),
  which name the documented interface and the prior candidate's own
  signature — never Gherkin text, `rationale`, expected/actual values, or
  any other acceptance-criterion content (R-ASSEMBLE-001). Each entry,
  of either kind, is printed as given, one line `- <entry>`, in the given
  order.

  This component MUST NOT derive `retry_feedback` itself: the list
  comes only from the caller.
