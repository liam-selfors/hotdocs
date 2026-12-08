# R-KCP-006

**R-KCP-006** — The result of the `R-KCP-005` run command MUST be
handled so:

- Exit 0: the last non-empty stdout line, decoded as JSON, is returned
  when it is a JSON object (a `dict`); otherwise `run` raises
  `AssetError("probe printed no JSON")`.
- A non-zero exit: `AssetError(<its last line>)`, the last non-empty
  line of its stderr, else of its stdout, stripped, else
  `<engine> exited <code>` (`interface/library.md`, "Engine
  processes").
- Still running after `TIMEOUT_SECONDS` (read at call time): the
  process is killed, `<found path> rm --force <name>` runs with the same
  `<name>` (its result ignored), and `run` raises
  `AssetError("timed out after <TIMEOUT_SECONDS> seconds")`, by default
  `timed out after 30 seconds`.
