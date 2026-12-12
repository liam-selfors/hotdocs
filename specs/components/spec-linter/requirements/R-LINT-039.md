# R-LINT-039

**R-LINT-039** — Each shared block (`specs/architecture/shared-code.md`,
  `D427`), a fenced block whose info string is `python shared=<name>` in
  a document under `specs/architecture/`, MUST have a `<name>` matching
  `^[a-z][a-z0-9]*(-[a-z0-9]+)*$` that no other block uses, and the line
  after its closing fence, stripped, MUST be `Tested by: comp-<slug>`
  naming a component whose `interface/library.md` `Implements:` line
  names that document. Each breach is one `fail` finding at the block's
  opening fence line, rule `R-LINT-039`, saying which of the three it
  is: `shared block <name>: invalid name`, `shared block <name>: name
  used twice` or `shared block <name>: needs a Tested by line naming a
  component that implements <document path>`.
