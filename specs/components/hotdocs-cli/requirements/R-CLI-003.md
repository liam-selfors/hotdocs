# R-CLI-003

**R-CLI-003** — For a row whose `model` is `required` or `optional`, the model MUST be settled before the component runs, by these steps in this order, over the arguments after the verb words. `load_config` is `gen/llm-endpoint/llm_endpoint.py`'s, found as `R-CLI-001` finds a module.

  1. `--model=<v>`, or `--model` followed by a token `<v>` that does not start with `--`, gives the model `<v>`. When `<v>` is blank or starts with `-`, it is a usage error (below) with the cause `--model needs a model id, not <repr(v)>`. A `--model` that is the last token, or whose next token starts with `--`, is a **bare** `--model` (`D442`): that one token is removed, and the next token stays an argument of its own.
  2. With a `--no-model` token, it is removed and nothing is injected.
  3. Otherwise, when no model was given, `load_config(<repo root>/hotdocs.toml)` is called. When it returns a provider and a model that is not `None`, `--model=<provider>:<model>` (a model string, per the glossary) is appended last, after the `--repo-root` token `R-CLI-002` may have appended; for an `optional` row, the line `hotdocs: using model <provider>:<model> from hotdocs.toml (pass --no-model to skip)` is also printed to stderr before the component runs, and for a `required` row nothing is.
  4. When step 3 found no model, because `load_config` returned `None` or a table whose `model` is `None` (`D441`), or raised `ValueError`, nothing is injected. A `ValueError`'s message is printed to stderr as one line, exactly `str(error)`. Then a bare `--model` is a usage error with the cause `--model has no value, and hotdocs.toml sets no model`. Otherwise, for a `required` row and no `ValueError`, the line `hotdocs: no model: pass --model=<provider>:<model>, or set model in the [llm] table of hotdocs.toml` is printed to stderr; an `optional` row prints nothing. The component then runs with the remaining tokens, `run` returning its code.

  A usage error here prints `usage error: <cause>` and then `usage: hotdocs <verb words> [args...]` to stderr, and `run` returns `2` without loading the component.

  An explicit model passes unchanged. A row whose `model` is `no` never consults `load_config`, never gains a `--model`, prints nothing about a model, and forwards every `--model` and `--no-model` token unchanged.
