---
id: comp-kind-container-policy
title: Kind container-policy
status: draft
owners: [pipeline-team]
depends_on: []
realizes: [P-ZERO-EDIT]
model_pin: claude-opus-5-5
sealed: false
---

# Kind container-policy

## Purpose

The adapter for the `container-policy` asset kind, the security boundary
for running model-written code: it checks that a policy file holds only
options that narrow what a container may do, lists the options it sets,
checks that `podman` or `docker` is installed and running, runs a probe
program under the policy that reports what the container can actually
do, and lists and applies the option deletions that measure how well a
test suite checks the policy.

## Rationale

See `D404`.

## Scope

**In scope:** layout checks, option names, finding the engine and the
probe image, the run command, the probe, strength sites and applying
one.

**Out of scope:** the agent image and running `agentic-generator`'s
commands (`specs/architecture/agent-sandbox.md`), deciding which assets
a component declares, scoring mutants, installing or starting an
engine.

## Definitions

The **engine** is the program "Finding the engine" in
`interface/library.md` selects; the **run command** is
`specs/architecture/asset-kind-container-policy.md`'s.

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

- The probe values are pinned against `podman` with cgroup v2; Docker
  Desktop is expected to report the same values but has not been
  checked.

## Change log

`D404`.
