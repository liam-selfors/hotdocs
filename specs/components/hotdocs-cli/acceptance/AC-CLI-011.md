# AC-CLI-011

Covers: R-CLI-008
Kind: generated-test

The project holds a fake component for the `verify` row whose `main`,
after logging, writes `started` to `<project>/state.txt`, then sleeps
60 seconds inside `try`, and in its `finally` writes `cleaned` to
`<project>/state.txt`, and a fake llm-endpoint whose load_config returns
`None`. A runner process, started with
`start_new_session=True`, calls `run(["verify"], tool_root=<fake tool
root>, cwd=<project>)` and exits with `sys.exit` of what it returns.

```gherkin
Given the runner has started and state.txt holds "started"
When SIGTERM is sent to the runner
Then the runner exits within 10 seconds with return code 143 and
  state.txt holds "cleaned"

Given the same, with SIGHUP sent instead
Then the runner exits within 10 seconds with return code 129 and
  state.txt holds "cleaned"

Given SIGTERM's handler is a recorder before run(["verify"]) is called
  in this process with a fake verify component that returns 7 at once
When run returns 7
Then SIGTERM's handler is that recorder again
```
