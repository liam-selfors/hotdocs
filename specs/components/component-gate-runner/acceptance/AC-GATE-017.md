# AC-GATE-017

Covers: R-GATE-009
Kind: generated-test

A spec bundle that cannot be built ends generate with one line
(`D425`), with the faked dependencies of AC-GATE-009.

```gherkin
Given a faked current_provenance_key that raises a PreconditionFailure
  whose message is "corpus is not lint-clean: specs/components/foo/component.md:3: R-LINT-024: cites D1"
When main runs generate for comp-foo with --model=m
Then it returns 1, stderr is exactly one line, "generate: comp-foo:
  corpus is not lint-clean: specs/components/foo/component.md:3:
  R-LINT-024: cites D1", and run_attempts was never called
```
