# AC-SCENARIO-015

Covers: R-SCENARIO-007
Kind: generated-test

```gherkin
Given a capability whose frontmatter declares drivers: [zeta, alpha],
  a planted adapter gen/driver-alpha/driver_alpha.py whose guidance()
  returns {"test_author": "  Use the alpha fixture.  "} and
  gen/driver-zeta/driver_zeta.py returning {"test_author": "Use zeta."},
  and one generated-test scenario with an injected author backend
  recording the bundle it receives
When run_capability_scenarios runs
Then the recorded bundle's testing is exactly
  "\n## Test driver: alpha\n\nUse the alpha fixture.\n## Test driver: zeta\n\nUse zeta."
  and the written test's first line is "# hotdocs-criterion: sha256:"
  followed by the SHA-256 of the canonical JSON of criterion_text,
  requirement_text, interface, glossary and that testing

Given the same capability declaring drivers: [nosuch] and no adapter
  for it in the project or the tool root
When run_capability_scenarios runs
Then the scenario is "fail" with reason "unknown test driver: nosuch"
  and the author backend was never called
```
