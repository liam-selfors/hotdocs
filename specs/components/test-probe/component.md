---
id: comp-test-probe
title: Test Probe
status: draft
owners: [pipeline-team]
depends_on: [comp-run-environment]
realizes: [P-ZERO-EDIT]
model_pin: claude-opus-5-5
sealed: false
---

# Test Probe

## Purpose

Checks a generated test file for defects of its own, before it is ever
run against real code: syntax, undefined names, imports that cannot
resolve, fakes whose signatures disagree with the interface they stand
in for, and failures that happen before the code under test is reached.
A test that fails for its own reasons says nothing about the code, so it
must be repaired rather than counted.

## Scope

**In scope:** static checks of one test's source; one run of it against
a stub module that stands in for the component under test; a report of
findings with a severity each.

**Out of scope:** running a test against the real code; writing or
repairing a test; deciding whether a criterion passes.

## Definitions

The **stub module** is a module named like the component's module whose
every attribute is a stand-in that raises `HotdocsProbeStubReached`, an
exception derived from `BaseException`, when called. A test **reaches**
the code under test when that exception ends it.

## Behavior

See `requirements/`.

## Interfaces

See `interface/`.

## Data

See `interface/data/`.

## Acceptance criteria

See `acceptance/`.

All are `kind: generated-test`: each passes a test's source text to
`probe` and checks the report.

## Non-functional constraints

See `constraints.md`.

## Open questions

None.

## Change log

- `D303`: initial spec; the fake-arity check moves here from
  `test-author`'s `R-AUTHOR-020`.
- `D343`: `R-PROBE-007`, `AC-PROBE-008`: the stub run supplies an
  `asset_runner` fixture through a `-p` plugin; `test-probe@1.2.0`.
- `D344`: `R-PROBE-008`, `AC-PROBE-009`: `probe` takes the `interpreter`
  the `python` adapter's `provision` reports, for the stub run and import
  resolution; `test-probe@1.3.0`.
- `D369`: `R-PROBE-005`, `R-PROBE-007`, `AC-PROBE-008`: `probe` takes
  the declared `assets`; an undeclared `asset_runner` path is a
  `test_bug`; `test-probe@1.4.0`.
- `D452`: `R-PROBE-010`, `AC-PROBE-011`: the stub run holds the bundle's
  shared fixtures as `hotdocs_fixtures`, never an unknown import;
  `test-probe@1.6.0`.
- `D455`: `R-PROBE-001`, `R-PROBE-004`, `AC-PROBE-012`, `AC-PROBE-013`:
  a string `ast.parse` cannot parse, for any reason, is not embedded
  code, and an unparsable test is a `syntax_error` finding, never an
  exception; `test-probe@1.7.0`.
- `D459`: `R-PROBE-011`, `AC-PROBE-014`: the stub run is contained; with no box, a test that signals a literal PID of 0 or less is not run.
