# AC-TRACK-022

Covers: R-TRACK-020
Kind: generated-test

The corpus has comp-foo, realizing P-FOO, and comp-bar, realizing P-BAR;
the faked provenance-checker (`interface/library.md`) reports a passing
hit for both. The faked capability-scenario-verifier records every call
with its keyword arguments; check_capability_provenance returns {"hit":
true, "reason": null, "capability_scenario_report": {<id>: {"overall":
"pass", "scenarios": [{"id": "CS-1", "kind": "compiled", "result":
"pass"}]}}, "environment_changes": []}, and run_capability_gates returns
the same with hit false. The secret-scanner stand-in returns {"flagged":
false, "matches": []}.

```gherkin
Given those fakes
When check_readiness(repo_root, model="m", seed=3, rerun=["P-FOO"]) is
  called
Then ready is true, run_capability_gates was called once, with ("P-FOO",
  repo_root, "m", 3, None) and rerun True, and
  check_capability_provenance was called for P-BAR only

Given a faked impact-analyzer reporting a blast radius of comp-foo alone
When check_readiness(repo_root, ["comp-foo"], model="m",
  rerun=["P-BAR"]) is called
Then run_capability_gates was called once, for P-BAR, and
  check_capability_provenance once, for P-FOO

Given run_capability_gates returning overall "fail" with CS-1 "fail"
When check_readiness(repo_root, model="m", rerun=["P-FOO"]) is called
Then ready is false and not_ready_reasons is exactly
  ["P-FOO: capability scenarios failed: CS-1"]

Given check_readiness replaced by a recording fake returning ready true
When main(["verify", "--rerun=P-FOO", "--rerun", "P-BAR", "--model=m",
  "--repo-root=<repo_root>"]) runs
Then it returns 0 and the fake received rerun ["P-FOO", "P-BAR"]

When main runs with ["verify", "--rerun=P-FOO",
  "--repo-root=<repo_root>"], and with ["verify", "--rerun=P-NOPE",
  "--model=m", "--repo-root=<repo_root>"]
Then each returns 2, the first stderr lines are "usage error: --rerun
  needs --model" and "usage error: no component realizes P-NOPE", and the
  fake was not called
```
