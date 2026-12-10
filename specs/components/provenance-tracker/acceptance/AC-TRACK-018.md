# AC-TRACK-018

Covers: R-TRACK-009
Kind: generated-test

Any faked provenance-checker provides current_sealed_key (returning None,
so every component here is generated), current_provenance_key,
check_provenance, and check_sealed_provenance (`interface/library.md`).

```gherkin
Given no changed_ids, specs/components/ holding comp-foo and comp-bar,
  a faked current_provenance_key that raises
  Exception("corpus is not lint-clean: specs/components/bar/component.md:12: R-LINT-024: cites D1")
  for comp-bar, and check_provenance reporting a passing hit for
  comp-foo
When check_readiness is called
Then it returns without raising; components["comp-foo"] is the hit;
  components["comp-bar"] is {"hit": False, "reason": "spec bundle
  unavailable: corpus is not lint-clean: specs/components/bar/component.md:12:
  R-LINT-024: cites D1"}; ready is false; and not_ready_reasons holds
  "comp-bar: spec bundle unavailable: corpus is not lint-clean:
  specs/components/bar/component.md:12: R-LINT-024: cites D1" and no
  entry naming comp-foo
```
