# R-TRACK-004

**R-TRACK-004** — This component MUST NOT read or depend on
  `component-gate-runner`'s own result type. `write_attempt_record`
  MUST receive `generation_result`/`verification_report` as plain-value
  parameters, handed over directly by the caller, never as a reference
  to a `component-gate-runner`-owned type.

  That type is `ComponentPipelineResult`. The source of
  `provenance_tracker.py` MUST NOT contain the text
  `component_gate_runner` or `ComponentPipelineResult` anywhere, comments
  and docstrings included; text about the caller says
  `component-gate-runner`.

  This keeps the dependency graph acyclic: `component-gate-runner`
  depends on this component.
