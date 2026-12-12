# AC-MUT-007

Covers: R-MUT-006
Kind: generated-test

```gherkin
Given specs/architecture/loader.md holding a fenced block with info
  string "python shared=finder" whose two lines are
  "def _is_gen(name):" and "    return name == 'gen'", followed by the
  line "Tested by: comp-owner"; comp-qux's interface/library.md holding
  "Implements: `specs/architecture/loader.md`"; qux.py holding
  "# hotdocs-shared begin finder", those two lines,
  "# hotdocs-shared end finder", then g(a, b) returning a < b; and one
  test that kills the mutant of "a < b"
When score is called for comp-qux
Then mutants is 1, killed is 1, mutation_score is 1.0 and
  shared_sites_skipped is 1

Given the same, but qux.py's copy has "return name != 'gen'"
When score is called for comp-qux
Then mutants is 2, shared_sites_skipped is 0 and mutation_score is 0.5

Given the same as the first, but the line after the block names
  comp-qux as "Tested by: comp-qux"
When score is called for comp-qux
Then mutants is 2 and shared_sites_skipped is 0
```
