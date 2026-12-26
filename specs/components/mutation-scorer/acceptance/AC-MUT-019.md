# AC-MUT-019

Covers: R-MUT-009
Kind: generated-test

Each scenario uses `run-environment.md`'s stand-in sandbox-exec, so each
job's runs get their own box, and the test reads each run's working
directory from the stand-in's log. `qux.py` defines a(x) returning
x + 1, b(x) returning x * 3 and c(x) returning x - 2, and one test asserts
all three.

```gherkin
Given HOTDOCS_MUTATION_JOBS set to "0"
When score is called with that test
Then mutants is 3, killed is 3, and the mutant runs used exactly 2
  distinct working directories: a value that is not a positive integer
  means the default

Given HOTDOCS_MUTATION_JOBS set to "3"
When score is called with that test
Then the mutant runs used exactly 3 distinct working directories

Given HOTDOCS_MUTATION_JOBS set to "3" and component.md's frontmatter
  holding "mutation_jobs: 1"
When score is called with that test
Then the mutant runs used exactly 1 working directory
