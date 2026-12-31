# Testing agentic-generator

All are `kind: generated-test`, with a `llm-tool-endpoint` stand-in that
drives the tools from a script.

A **loop stand-in** is `<repo_root>/gen/llm-tool-endpoint/llm_tool_endpoint.py`
defining `run_tool_loop(system, prompt, model, tools, execute, *,
max_turns=40, max_tool_calls=120, wall_seconds=1800.0, repo_root=None,
claude_command="claude")` that records its arguments to a file, calls
`execute(name, arguments)` for each step of a script the test wrote to
a JSON file, records each `(name, arguments, text, is_error)` it gets
back, and returns an object with `text`, `transcript`, `turns`,
`tool_calls`, `stop` and `model_call_error`.

A **generator stand-in** is `<repo_root>/gen/generator/generator.py`
defining `GenerationResult` as a dataclass with `generator`'s fields in
order, every one defaulted (`component_id=""`, `spec_bundle_hash=""`,
`model=""`, `prompt_version=""`, `cache_hit=False`, `files={}`,
`model_call_error=None`, `refused=None`, `retry_feedback=None`,
`mode="single"`, `transcript_sha256=None`, `turns=1`, `tool_calls=0`,
`isolation=None`), `check_write_allowed(bundle, repo_root=None)`
returning `None`, `render_prompt_sections(bundle, retry_feedback=None)`
returning `[("Spec", "SPEC TEXT"), ("Component interface", "IFACE TEXT")]`,
`write_files(component_id, files, repo_root=None)` recording its
arguments to a file, and `check_assets(component_id, files,
repo_root=None)` recording its arguments to a file and returning
`("malformed_layout", ["static/app.txt: bad"])` when some file's content
contains `bad`, else `(None, [])`, and
`check_asset_environment(component_id, repo_root=None)` returning
`("environment", ["fake needs fakeprog >= 2"])` when
`<repo_root>/NO_ENV` exists, else `(None, [])`. A bundle is any mapping with `component_id`,
`spec_bundle_hash` and `hint_code`.

**Engines.** Unless a criterion says otherwise, a test sets
`agentic_generator.CONTAINER_ENGINES` to `("/nonexistent/engine",)`
before calling, so no image is made and isolation is `none`. A
criterion that names the **real engine** leaves `CONTAINER_ENGINES` at
its default and needs `podman` or `docker` running; without one the
test fails, never skips.

An **engine stand-in** is an executable script `<tmp>/bin/engine`
(first line `#!` and the test's `sys.executable`, mode `0o755`), named
by setting `CONTAINER_ENGINES` to `(str(<tmp>/bin/engine),)`. It
appends `json.dumps(sys.argv[1:])` and `\n` to `<tmp>/engine.log`, then:
for `--version` prints `podman version 6.2.1`; for `info` exits 0; for
`image inspect` exits 1 when `<tmp>/NO_IMAGE` exists, else 0; for
`build` appends the text of the file after `--file` to
`<tmp>/containerfile.log` and then exits 0, or, when `<tmp>/BUILD_FAILS`
exists, prints `step 1` and `boom` on two lines and exits 1 after
appending; for `run`
prints `ran` and exits 0; for anything else exits 0.

## Hash values

A test builds every value of 40 or more hex digits in code from one
repeated character, such as `"sha256:" + "a" * 64`, never from mixed
digits, repeated or not: the repository's secret scan reads such a
literal as a secret. The hash of planted bytes is computed from them.
