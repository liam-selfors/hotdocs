---
id: comp-llm-vision
title: LLM vision
status: draft
owners: [pipeline-team]
depends_on: [comp-llm-endpoint]
realizes: [P-MERGE-VISIBILITY]
model_pin: claude-opus-5-5
sealed: false
---

# LLM vision

## Purpose

Send one prompt with PNG images to a model that can see them, through
the same provider configuration `llm-endpoint` resolves, and return its
reply or a classified failure. It lets a judge look at the pages a
component's browser criteria left on screen.

## Rationale

See `D396`, `D417`. A separate component keeps `llm-endpoint`'s interface, read
by nine components, unchanged.

## Scope

**In scope:** checking the images, resolving the provider, the request
for `anthropic`, `openai`, `openai-compatible` and `claude-cli`, the
reply, and classifying failures.

**Out of scope:** other providers (reported as unsupported), retries,
call logging, images other than PNG.

## Definitions

None.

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

- `gemini` and `ollama` take images too; each is a request shape of its
  own, added when a project needs it.

## Change log

`D396`, `D417`.
