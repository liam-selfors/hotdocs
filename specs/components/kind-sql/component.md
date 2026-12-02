---
id: comp-kind-sql
title: Kind sql
status: draft
owners: [pipeline-team]
depends_on: []
realizes: [P-ZERO-EDIT]
model_pin: claude-opus-5-5
sealed: false
---

# Kind sql

## Purpose

The adapter for the `sql` asset kind: it checks that a generated `.sql`
file holds only views and named queries DuckDB can parse, lists their
names, checks that the DuckDB command-line program is available and
installs the project's extensions, runs one view or named query against
JSON fixture tables in a `duckdb` process, and lists and applies the
token mutations that measure how well a test suite checks the SQL.

## Rationale

See `D405`.

## Scope

**In scope:** layout checks, surface names, the DuckDB version check and
extension installs, running one view or named query, strength sites and
applying one.

**Out of scope:** deciding which assets a component declares, scoring
mutants, running pytest, installing DuckDB itself, how a component's
own Python runs its SQL.

## Definitions

The **scan** and **statements** are those `interface/library.md` states;
every function reads the asset through them.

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

- `run` finds the lockfile and extension directory from the `gen`
  directory above the asset. In the mutation sandbox that is the
  sandbox's own `gen`, so a project whose SQL needs an extension loads
  none there; `run-environment` passing `repo_root` with each asset, as
  it does for drivers, would close this.
- `==`, `>>`, `<<` and `=>` are not in the scan's operator list, so
  `==` gives two `=` sites whose mutants do not parse.

## Change log

`D405`.
