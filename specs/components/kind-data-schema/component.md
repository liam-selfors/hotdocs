---
id: comp-kind-data-schema
title: Kind data-schema
status: draft
owners: [pipeline-team]
depends_on: []
realizes: [P-ZERO-EDIT]
model_pin: claude-opus-5-5
sealed: false
---

# Kind data-schema

## Purpose

The adapter for the `data-schema` asset kind: it checks that a generated
schema file is a JSON Schema in the kind's fixed subset, lists the root's
properties and definitions, validates JSON values against the schema in
Python with exact error messages, and lists and applies the one-rule
perturbations that measure how well a test suite checks it.

## Rationale

See `D406`.

## Scope

**In scope:** layout checks, surface names, validation behind
`asset_runner`, strength sites and applying one.

**Out of scope:** JSON Schema keywords outside the subset, remote
`$ref`s, deciding which assets a component declares, scoring mutants.

## Definitions

A **place**, a **pointer**, **number**, **integer** and **JSON-equal**
are as `specs/architecture/asset-kind-data-schema.md` "Layout" defines
them; a place is a schema object at a pointer in the asset.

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

`D406`.
