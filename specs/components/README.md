# Components

One subdirectory per component, flat namespace, no nesting:

```
<component>/
  component.md      # root: frontmatter + narrative + pointers
  requirements/     # one R-id per file
  interface/
    cli.md
    library.md
    data/           # one schema/type per file
  acceptance/       # one AC-id per file
    fixtures/       # optional: test helpers the criteria import (D452)
  testing.md        # optional: what every test author of this component sees
  constraints.md    # non-functional requirements — stays one file (D1)
```

See `SPEC_GUIDELINES.md` §3.4 (anatomy) and §4 (sizing / when to split).
What each component does, and what it depends on, is in
[`specs/architecture/pipeline-decomposition.md`](../architecture/pipeline-decomposition.md).
How each first landed is in `notes/bootstrap-history.md`.
