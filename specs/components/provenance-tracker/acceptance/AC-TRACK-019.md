# AC-TRACK-019

Covers: R-TRACK-018
Kind: generated-test

Any faked provenance-checker provides current_sealed_key (returning None),
current_provenance_key, check_provenance and check_sealed_provenance
(`interface/library.md`); the corpus has the one component comp-foo.
The faked verifier-orchestrator
(`<repo_root>/gen/verifier-orchestrator/verifier_orchestrator.py`) has
`verify`, and the faked license-scanner
(`<repo_root>/gen/license-scanner/license_scanner.py`) has `scan`; each
records its calls outside repo_root. The secret-scanner stand-in returns
{"flagged": false, "matches": []}. check_provenance returns hit false, reason
"environment differs" and environment_changes
["python: python 3.13.18 -> 3.13.20"], which the messages below give as
it is, being the only entry. "No judge or test author" means that verify
gets those two arguments and no keyword argument.

```gherkin
Given verify returning {"overall": "pass", "requirement_results": {}}
  and scan returning {"blocked": false}
When check_readiness(repo_root, rerun_on_env_drift=True) is called
Then ready is true, not_ready_reasons is [], verify was called once
  with ("comp-foo", repo_root) and no judge or test author, scan was
  called once with ("comp-foo", repo_root) after verify, and
  components["comp-foo"] has hit false, reason "environment differs"
  and rerun {"verification_report": {"overall": "pass",
  "requirement_results": {}}, "license_scan": {"blocked": false}}

Given the same fakes
When check_readiness(repo_root) is called
Then ready is false, neither verify nor scan was called, and
  not_ready_reasons is exactly
  ["comp-foo: environment differs (python: python 3.13.18 -> 3.13.20) — hotdocs generate comp-foo re-verifies the committed code"]

Given verify returning {"overall": "fail", "requirement_results":
  {"R-FOO-002": "fail", "R-FOO-001": "fail", "R-FOO-003": "pass"}}
When check_readiness(repo_root, rerun_on_env_drift=True) is called
Then ready is false and not_ready_reasons is exactly
  ["comp-foo: environment differs (python: python 3.13.18 -> 3.13.20) — failed when run again here: verification (R-FOO-001, R-FOO-002)"]

Given verify returning {"overall": "fail", "requirement_results": {}}
When check_readiness(repo_root, rerun_on_env_drift=True) is called
Then the entry ends "— failed when run again here: verification"

Given verify returning overall "pass" and scan returning
  {"blocked": true}
When check_readiness(repo_root, rerun_on_env_drift=True) is called
Then ready is false and not_ready_reasons is exactly
  ["comp-foo: environment differs (python: python 3.13.18 -> 3.13.20) — failed when run again here: license_scan"]

Given check_provenance returning hit false, reason "no manifest"
When check_readiness(repo_root, rerun_on_env_drift=True) is called
Then neither verify nor scan was called and not_ready_reasons is exactly
  ["comp-foo: no provenance for current spec state (no manifest) — run hotdocs generate comp-foo"]
```
