---
id: comp-agentic-generator
title: Agentic Generator
status: draft
owners: [pipeline-team]
depends_on: [comp-generator, comp-llm-tool-endpoint, comp-kind-container-policy, comp-run-environment]
assets: [container-policy:sandbox/policy.txt]
realizes: [P-ZERO-EDIT]
model_pin: claude-opus-5-5
sealed: false
---

# Agentic Generator

## Purpose

Generates a component's code the way a developer would: the model reads
its spec bundle, writes the module, imports it, writes and runs its own
tests, and revises, inside a sandbox it cannot leave, until it calls
`finish`. Returns the same `GenerationResult` single-shot generation
does, so the verifier and the gate treat both alike.

## Scope

**In scope:** building the sandbox from the bundle; the tools and their
path rules; running the model's code in a container under its declared
policy; turning
`work/` into a `GenerationResult` and writing it to `gen/<component>/`.

**Out of scope:** verifying the candidate; caching; retrying; the tool
loop's wire formats (`llm-tool-endpoint`).

## Definitions

No deltas from `specs/glossary.md`.

## Behavior

See `requirements/`.

## Interfaces

See `interface/`.

## Data

`generator`'s `GenerationResult`.

## Acceptance criteria

See `acceptance/`.

## Non-functional constraints

See `constraints.md`.

## Open questions

None.

## Change log

`D309`, `D343`, `D344`, `D404`, `D452`.
- `D459`: `R-AGENT-012`, `AC-AGENT-015`: model code run on the host is contained.
- `D463`: `R-AGENT-013`, `AC-AGENT-016`: every command run starts in a session of its own and is ended in a `finally`.
