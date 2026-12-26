# `MutationResult`

```json
{
  "mutation_score": 0.92,
  "mutation_error": null,
  "faulty_tests": [],
  "faulty_output": {},
  "mutants": 25,
  "killed": 23,
  "survivors": ["qux.py:12: a < b -> a >= b", "qux.py:30: x + 1 -> x - 1"],
  "shared_sites_skipped": 4,
  "signal_sites_skipped": 0,
  "containment": "contained by sandbox-exec"
}
```

A dataclass with these fields and `to_dict()`. `mutation_score` is
killed over mutants, `1.0` with no mutants, and `null` whenever
`mutation_error` is set or no test was left to run; `faulty_tests` are
the given paths that failed alone in the sandbox
(`specs/architecture/mutation-runs.md`, "Faulty tests"), in the order
given, and `faulty_output` maps each of them to the last 20 lines its
run alone printed (`D458`), `{}` when there are none. `survivors` holds the `description` of every mutant the tests did not
kill, in site order (`R-MUT-002`), `[]` when none ran.
`shared_sites_skipped` counts the Python sites dropped as lying
in a matching shared-block copy (`R-MUT-006`); they are not in
`mutants`.

`containment` is the `note` of the `containment()` call this `score`
made, `null` when nothing ran, and `signal_sites_skipped` counts the
Python sites not mutated because no box contained the runs
(`specs/architecture/run-environment.md`, "When a run is not
contained", `D459`); neither kind of skipped site is in `mutants`.
