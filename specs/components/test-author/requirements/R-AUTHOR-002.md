# R-AUTHOR-002

**R-AUTHOR-002** — The `CriterionBundle` MUST NOT include the target
  component's actual `gen/<component>/` source code — only its
  `interface/` contract, so the test stays independent of the code.
  `author_test` never reads a file under the target component's own
  `gen/<component>/`, and no prompt holds any of its text. That covers the first prompt and
  the at most two repair prompts a test whose probe is not `ok` leads to.
