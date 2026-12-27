# Library

```
assemble(component_id: str, repo_root: Path, mode: str = "cold") -> SpecBundle
assemble_criterion(component_id: str, criterion_id: str, repo_root: Path) -> CriterionBundle
criterion_headers(component_id: str, repo_root: Path) -> dict[str, str]
```

The module also defines `class PreconditionFailure(Exception)`, which
all three raise for every refusal the requirements name; its `str` is the
message the requirement gives.

All three are pure functions over the filesystem state at `repo_root` — no
network access, no model calls, no side effects.

A `depends_on` entry containing `:` is an upstream project's component
(`R-ASSEMBLE-019`); `upstream-linker` is loaded only for a target that
has one.

Implements: `specs/architecture/cli-conventions.md`, `specs/architecture/test-reuse.md`, `specs/architecture/asset-kinds.md`
