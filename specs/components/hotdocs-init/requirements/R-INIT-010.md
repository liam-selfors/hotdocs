# R-INIT-010

**R-INIT-010** — `--check` MUST check an initialised project without changing anything, before a long `generate` (`D418`). Given with any flag but `--model`, it is a usage error. When `<dir>/.hotdocs-tool.json` does not exist, it prints `not an initialised project: <dir>` to stderr and returns `1`. Otherwise it writes no file, asks nothing, copies nothing, and does only this, through `output_fn`, in order:

  - the R-INIT-003 report, the provider being the one `load_config(<dir>/hotdocs.toml)` returns;
  - when `load_config` returns a table, `check_connection(provider, model, base_url=..., api_key_env=..., auth=...)`, `model` being `--model`'s value when given, exactly as given, else the table's, passing each keyword only when the table has a value for it, printed as `connection ok` or `connection failed: <category>: <message>`, and a `ValueError` from it as `connection failed: invalid: <message>`;
  - when it returns a table whose `model` is `None` and `--model` is not given, nothing says which model to test, so `check_connection` is not called and it prints `missing: a model` / `  fix: hotdocs init --check --model <name>, or set model in the [llm] table of hotdocs.toml` (`D441`);
  - when it returns `None`: `missing: a model provider` / `  fix: hotdocs init --reconfigure`; when it raises `ValueError`: `connection failed: invalid: <message>`; and when `<tool_root>/gen/llm-endpoint/llm_endpoint.py` does not exist, `provider not configured: gen/llm-endpoint is missing`, calling neither.

It returns `0` when nothing was missing and the connection is ok, else `3`. It prints no next steps.
