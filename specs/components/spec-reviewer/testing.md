# Testing spec-reviewer

**The synthetic corpus.** Every criterion's corpus lives under a fresh
temporary `repo_root` and MUST lint clean (`check` lints it first). A
component with a second requirement adds `requirements/R-FOO-002.md`
the same way: `# R-FOO-002`, a blank line, then its bold line; every
requirement file's first line is `# <its id>`, and every requirement
has a covering criterion.

Each file is written exactly as shown, `---` in column 0 of line 1,
never through `textwrap.dedent` over interpolated text.

`specs/glossary.md`:

```
# Glossary

- **Foo** — a test term.
```

`specs/components/foo/component.md` (a dependent adds
`depends_on: [comp-foo]` in place of `[]`, with its own id and
`source_path`):

```
---
id: comp-foo
title: Foo
status: draft
owners: [team-a]
sealed: true
source_path: legacy/foo/
depends_on: []
---

# Foo

## Purpose

Foo doubles a number.
```

`requirements/R-FOO-001.md`: `# R-FOO-001`, a blank line, then
`**R-FOO-001** — \`foo(x)\` MUST return \`2 * x\`.`

`acceptance/AC-FOO-001.md`:

````
# AC-FOO-001

Covers: R-FOO-001
Kind: generated-test

```gherkin
Given x = 2
When foo(x) is called
Then it returns 4
```
````

`interface/library.md`: `# Library` and a fenced `foo(x: int) -> int`.
`constraints.md`: `# Constraints` and `None.`

This corpus gives no finding of its own: it has no `interface/data/`, no
`interface/assets/` and no `assets:` line, and `foo`, `x` and `4` stand
in what `AC-FOO-001`'s test author sees. No component in it has a
Definitions section, so `lint` never asks its judge, and every prompt a
backend receives is one criterion's. A criterion's prompt holds its own
id, such as `AC-FOO-001`, and no other criterion's. A second criterion "written like"
the first is the same file with its own id in the heading.

**Assets.** An `assets:` line whose items are `javascript:<path>`, with or
without their interface files, keeps the corpus lint-clean: nothing has
to exist at those paths, no asset kind has to be planted, and lint says
nothing of a missing interface file. An interface file holding only
`# Asset b.js` has no fact, so it gives no `uncovered` finding either.

**The baz corpus** is the corpus above with these changes:

- `specs/glossary.md`'s entry reads
  ``- **Foo** — a test term, kept in `glossed_word`.``
- foo's `interface/library.md` ends with the line ``Returns `dep_word`.``
- `specs/components/baz/`: a `component.md` like foo's with `id:
  comp-baz`, `title: Baz`, `source_path: legacy/baz/`, `depends_on:
  [comp-foo]`, the heading `# Baz` and the Purpose `Baz adds one.`;
  `constraints.md` like foo's; `interface/library.md` with `# Library`, a
  fenced `baz(x: int) -> int` and the last line
  ``Returns `iface_word`.``; `requirements/R-BAZ-001.md` with
  `# R-BAZ-001`, a blank line and
  ``**R-BAZ-001** — `baz(x)` MUST return `x + 1`, as `seen`.``;
  and `acceptance/AC-BAZ-001.md` with the heading `# AC-BAZ-001`,
  `Covers: R-BAZ-001`, `Kind: generated-test` and the block

```
Given x = 2 and `given_word`
When baz(x) is called
Then it returns 3, `dep_word`, `glossed_word`, `iface_word`, `nowhere_word` and `seen<x>`
```

**Stand-ins.** Each dependency is looked for on its own, so a test
plants one, such as `gen/llm-endpoint/`, and the others are the tool's
real ones.

All criteria are `kind: generated-test`, with an injected mock model.

## Hash values

A test builds every value of 40 or more hex digits in code from one
repeated character, such as `"sha256:" + "a" * 64`, never from mixed
digits, repeated or not: the repository's secret scan reads such a
literal as a secret. The hash of planted bytes is computed from them.
