---
id: arch-shared-code
title: Shared Code Blocks
status: draft
owners: [pipeline-team]
depends_on: []
---

# Shared code blocks

How code that an architecture rule makes every implementing component
carry is tested once, by one owner, instead of in every copy (`D427`).

## Declaring a block

A document under `specs/architecture/` declares a **shared block** as a
fenced code block whose info string is `python shared=<name>`, `<name>`
matching `^[a-z][a-z0-9]*(-[a-z0-9]+)*$` and unique among every
document's blocks. The line after the closing fence, stripped, MUST be
`Tested by: comp-<slug>`, naming the block's **owner**: a component
whose `interface/library.md` names the document on its `Implements:`
line. The owner's criteria cover the block like any of its code.

The block MUST be self-contained: top-level statements that use only
names it defines itself, Python's built-ins and the standard library,
so it behaves the same in every module that holds it. The document says
in its own words that an implementing component copies the block
verbatim between the markers below.

## A copy

In a component that implements the document, a copy is a run of lines
at column 0 of one `.py` file of its code directory:

```
# hotdocs-shared begin <name>
<the block's lines>
# hotdocs-shared end <name>
```

A copy **matches** when its lines between the markers, each with
trailing whitespace removed, equal the block's lines, each with
trailing whitespace removed. A marked run that does not match, or that
names a block of a document the component does not implement, is
ordinary code.

## Mutation

For every component but the block's owner, a Python mutation site whose
line lies inside a matching copy, markers included, is not a mutant
(`specs/architecture/mutation-runs.md`). In the owner, every site
counts. Only a byte-for-byte copy of reviewed spec text is ever
exempt, so marking other code changes nothing.
