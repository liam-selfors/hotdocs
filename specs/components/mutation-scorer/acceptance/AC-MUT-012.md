# AC-MUT-012

Covers: R-MUT-009
Kind: generated-test

Each test appends `os.getcwd()` and a newline to a log file outside
`repo_root`, whose path is written into its source.

```gherkin
Given qux.py defining a(x) returning x + 1, b(x) returning x * 3 and
  c(x) returning x - 2, and one test asserting qux.a(1) == 2,
  qux.b(2) == 6 and qux.c(5) == 3
When score is called with HOTDOCS_MUTATION_JOBS set to "2"
Then mutation_score is 1.0, mutants is 3, survivors is [], and the log
  holds exactly 2 distinct directories, neither under repo_root

Given the same, with component.md's frontmatter also holding
  "mutation_jobs: 1"
When score is called with HOTDOCS_MUTATION_JOBS set to "2"
Then mutation_score is 1.0, mutants is 3, and the log holds exactly 1
  distinct directory
