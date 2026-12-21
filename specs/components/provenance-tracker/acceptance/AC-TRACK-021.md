# AC-TRACK-021

Covers: R-TRACK-019
Kind: generated-test

The corpus has the one component comp-foo, which realizes P-FOO, and its
faked provenance-checker (`interface/library.md`) reports a passing hit.
The faked capability-scenario-verifier
(`<repo_root>/gen/capability-scenario-verifier/capability_scenario_verifier.py`)
records every call; its check_capability_provenance returns {"hit": false,
"reason": "environment differs", "capability_scenario_report": null,
"environment_changes": ["python: python 3.14.6 -> 3.13.9"]}. The
secret-scanner stand-in returns {"flagged": false, "matches": []}.

```gherkin
Given rerun_capability_scenarios returning R = {"P-FOO": {"overall":
  "pass", "scenarios": [{"id": "CS-FOO-001", "kind": "generated-test",
  "result": "pass"}]}}
When check_readiness(repo_root, rerun_on_env_drift=True) is called, and
  again with model="m"
Then each time ready is true, not_ready_reasons is [],
  rerun_capability_scenarios was called once with ("P-FOO", repo_root),
  run_capability_gates was never called, and capabilities["P-FOO"] is the
  check result's fields plus rerun {"capability_scenario_report": R}

Given rerun_capability_scenarios returning {"P-FOO": {"overall": "fail",
  "scenarios": [{"id": "CS-FOO-001", "kind": "generated-test", "result":
  "fail"}, {"id": "CS-FOO-002", "kind": "generated-test", "result":
  "pass"}, {"id": "CS-FOO-003", "kind": "compiled", "result": "fail"}]}}
When check_readiness(repo_root, rerun_on_env_drift=True) is called
Then ready is false and not_ready_reasons is exactly
  ["P-FOO: environment differs (python: python 3.14.6 -> 3.13.9) — scenarios failed when run again here: CS-FOO-001, CS-FOO-003"]

When check_readiness(repo_root) is called
Then rerun_capability_scenarios was not called, ready is false and
  not_ready_reasons is exactly
  ["P-FOO: environment differs (python: python 3.14.6 -> 3.13.9) — pass --model for a fresh run, or --rerun-on-env-drift to run its committed tests here"]

Given the check's reason is "content differs" and its
  environment_changes []
When check_readiness(repo_root, rerun_on_env_drift=True) is called
Then rerun_capability_scenarios was not called and not_ready_reasons is
  exactly ["P-FOO: needs a fresh run; pass --model"]
```
