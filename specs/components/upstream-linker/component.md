---
id: comp-upstream-linker
title: Upstream Linker
status: draft
owners: [pipeline-team]
depends_on: [comp-kind-python]
realizes: [P-ZERO-EDIT]
model_pin: claude-opus-5-5
sealed: false
---

# Upstream Linker

## Purpose

Lets a project build on another hotdocs project installed as a package
in its python environment: reads the `[[upstream]]` tables of
`hotdocs.toml`, finds each upstream's tool root through that
environment's interpreter, and writes and checks the shims that make an
upstream component loadable from the project's own `gen/`.

## Scope

**In scope:** the `[[upstream]]` configuration; the qualified ids in
the project's `depends_on` lines; the environment lookup; shim text,
`hotdocs upstream sync`, and the findings `hotdocs lint` reports about
upstreams.

**Out of scope:** what a dependent's spec bundle holds
(`spec-bundle-assembler`); the lock's pin rule and the environment's
package closure (`kind-python`); installing an upstream, which is the
project's lock or the developer's `pip install`.

## Definitions

No deltas from `specs/glossary.md`.

## Behavior

See `requirements/`.

## Interfaces

See `interface/`.

## Data

None beyond `interface/library.md`.

## Acceptance criteria

See `acceptance/`.

## Non-functional constraints

See `constraints.md`.

## Open questions

None.

## Change log

`D415`.
