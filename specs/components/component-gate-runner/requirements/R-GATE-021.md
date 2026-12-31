# R-GATE-021

**R-GATE-021** — With `reverify_only` true and `model` `None`
  (`D471`), `run_component_gates` MUST NOT call `make_closures`. Every
  path that calls no model is unchanged. Before a re-verification
  (`R-GATE-017`) or a sealed component's run (`R-GATE-007`) it finds the
  criteria that need a model:

  - each `specs/components/<slug>/acceptance/<id>.md` with a line that,
    stripped, is `Kind: llm-judge`;
  - unless sealed, each id `criterion_headers(component_id, repo_root)`
    gives whose committed test is missing or has another first line
    (`R-GATE-020`).

  With none, `verify(component_id, repo_root)` runs, exactly those
  arguments, and counts as usual. But when a non-sealed component's
  report fails, and at least one criterion is `"fail"` and each such
  one's `failure_detail.message` is exactly `test authoring failed: none: no test author`,
  those criteria need a model.

  With some, nothing more is called and the result is `blocked`: `block_reason` `"model_needed"`,
  `verification` and both scans `None`, `miss_reason` the check's
  `reason` (sealed: `None`), and `notes` `check_provenance`'s (sealed:
  none) followed by exactly
  `<component-id> needs a model to re-verify <ids>: pass --model=<provider>:<model>`,
  `<ids>` sorted, joined by `, `, and `<provider>:<model>` literal.
