# R-VISION-006

**R-VISION-006** — For `claude-cli`, `complete_with_images` MUST run
  `[claude_command, "-p", "--model", <resolved model>, "--tools", "",
  "--input-format", "stream-json", "--output-format", "stream-json",
  "--verbose", <auth flag>]` with standard input exactly one JSON line,
  `{"type": "user", "message": {"role": "user", "content": [<the R-VISION-004 image blocks>, {"type": "text", "text": <prompt>}]}}`
  followed by `"\n"`. The auth flag and environment follow
  `specs/architecture/claude-cli-adapter.md` "Authentication", and the
  reply and its failures follow "The reply" and "Failures" there; a
  timeout is category `timeout` and a missing command `network`.
