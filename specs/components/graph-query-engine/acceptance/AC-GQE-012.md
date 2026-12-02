# AC-GQE-012

Covers: R-GQE-001
Kind: generated-test

```gherkin
Given the fixture corpus of specs/architecture/graph-query-engine-fixture.md
  written under a temporary repo_root
When load_views runs and nodes is queried
Then its rows, as a set of (id, title, status, kind, owner_component_id),
  are exactly ("comp-foo", "Foo", "draft", "component", None),
  ("comp-bar", "Bar", "draft", "component", None),
  ("P-X", "X", "draft", "capability", None),
  ("VAR-X", "V", "draft", "var", None),
  ("D1", "One", "ratified", "decision", None),
  ("D2", "Two", "draft", "decision", None),
  ("G-FOO-001", None, None, "guarantee", "comp-foo"),
  ("R-FOO-001", None, None, "requirement", "comp-foo"),
  ("R-FOO-002", None, None, "requirement", "comp-foo"),
  ("AC-FOO-001", None, None, "acceptance", "comp-foo"),
  ("CS-X-001", None, None, "capability_scenario", None) and
  ("CS-X-002", None, None, "capability_scenario", None)
```
