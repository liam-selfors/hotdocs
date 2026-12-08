# R-AGENT-009

**R-AGENT-009** — When an engine is usable, `generate_agentic` MUST make
  the agent image exactly as `specs/architecture/agent-sandbox.md`'s
  Running code section says, after the checks of `R-AGENT-001` and
  before the sandbox exists or any model call: the image text, the tag
  from its SHA-256, `<engine> image inspect <tag>` and, when that
  fails, `<engine> build --tag <tag> --file <dir>/Containerfile <dir>`.
  A failed build MUST return a `GenerationResult` with
  `model_call_error` `{"category": "environment", "message":
  "agentic sandbox: image build failed: <last non-empty output line>"}`,
  `mode` `"agentic"`, `turns` `0` and `tool_calls` `0`, without calling
  `run_tool_loop`; `<dir>` is removed whatever the outcome.
