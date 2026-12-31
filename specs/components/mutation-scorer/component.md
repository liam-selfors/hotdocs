---
id: comp-mutation-scorer
title: Mutation Scorer
status: draft
owners: [pipeline-team]
depends_on: [comp-run-environment]
realizes: [P-ZERO-EDIT]
model_pin: claude-opus-5-5
sealed: false
---

# Mutation Scorer

## Purpose

Measures how strong a component's passing tests are: it copies the
component's code into a sandbox, makes one small wrong change at a
time to its Python and to each declared asset, and reports the share of
those mutants the tests catch. A test that only passes where the
criterion ran, and fails in the sandbox, is reported as faulty.

## Scope

**In scope:** the mutation sandbox; the baseline run; the strength
sites of every asset kind and applying each alone; per-mutant runs and
timeouts; finding faulty tests when the baseline fails; one score.

**Out of scope:** choosing which tests to score; the bar a score must
meet; the verdict.

## Definitions

No deltas from `specs/glossary.md`.

## Behavior

See `requirements/`.

## Interfaces

See `interface/`.

## Data

See `interface/data/`.

## Acceptance criteria

See `acceptance/`.

## Non-functional constraints

See `constraints.md`.

## Open questions

None.

## Change log

`D383`.

- `D457`, `D458`: `R-MUT-002` to `R-MUT-004`, new `R-MUT-008` and
  `R-MUT-009`, `AC-MUT-009` to `AC-MUT-015`: a copy of the repo per job,
  restored after each mutant, with each run's own temporary folder and a cap on what it writes;
  covering tests first with `-x`; a limit per test; a mutant timed out
  on a loaded machine run once more alone; parallel jobs; the sandbox's
  output in errors and `faulty_output`.
- `D459`: `R-MUT-010`, `AC-MUT-016`: every run contained; with no box, one job and no mutants on lines that send signals.
- `D459`: `AC-MUT-017` to `AC-MUT-019`: the copy restored after each kind of change and counted beyond its own files, per-test and mutant limits, load gating, jobs; `R-MUT-007` uses `run-environment`'s `kill_tree` and `end_marked`.
- `D461`: `R-MUT-002`, `AC-MUT-020`: the mutant is applied again and checked in place before each of its runs, the lone rerun included.
- `D464`: `R-MUT-008`, `R-MUT-010`, `AC-MUT-021`–`AC-MUT-024`: a test's own limit covers only its body; every run has the write rule.
- `D466`: `R-MUT-007`, `AC-MUT-025`: `kill_tree` only for a run still going.
- `D467`: `R-MUT-011`, `AC-MUT-026`: an exception ends every job's current run before it propagates.
