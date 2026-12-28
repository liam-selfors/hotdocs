# Testing provenance-tracker

**A corpus.** A component is `specs/components/<slug>/component.md` with
frontmatter `id: comp-<slug>` and `realizes: [P-FOO]` (a YAML list,
absent for none). A capability needs no file of its own.

**Stand-ins** are modules at `<repo_root>/gen/<slug>/<module>.py`,
`<module>` the slug with `-` as `_`, such as
`gen/provenance-checker/provenance_checker.py` and
`gen/impact-analyzer/impact_analyzer.py`. They record calls outside
`repo_root`.

- A provenance-checker stand-in's `current_sealed_key` returns `None` and
  its `current_provenance_key` an object with `spec_bundle_hash`,
  `spec_bundle_parts`, `gate_versions`, `indirect_code` `{}` and
  `testing_hash` `None`, unless a criterion says otherwise. A component
  has a `gen/<slug>/.provenance.json` only when a criterion plants one;
  with those defaults a missing one changes nothing (`R-TRACK-022`,
  `R-TRACK-023`). A **passing hit** is `check_provenance` returning
  `{"hit": True, "reason": None, "verification_report": {"overall":
  "pass", "requirement_results": {}}, "license_scan": {"blocked": False},
  "secret_scan": None, "environment_changes": []}`.
- An impact-analyzer stand-in's `compute_blast_radius` takes the
  documented parameters and returns `{"impacted": [{"component_id":
  "comp-foo", "reason": "direct", "via": None}],
  "precondition_error": None}` with the ids a criterion names.
- With no `changed_ids`, `impact-analyzer` is never loaded.
- `component-gate-runner` is never loaded: a criterion that checks it
  plants `gen/component-gate-runner/component_gate_runner.py`, whose
  module body appends a line to a file outside `repo_root`, and asserts
  that file is never written.
