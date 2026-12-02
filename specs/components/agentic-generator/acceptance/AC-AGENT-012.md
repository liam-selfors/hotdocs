# AC-AGENT-012

Covers: R-AGENT-004
Kind: generated-test

```gherkin
Given a generator stand-in, an engine stand-in (no NO_IMAGE), and a
  loop stand-in whose script writes "work/widget.py" with "A = 1",
  calls check_import, then finish
When generate_agentic(bundle for comp-widget, "m", repo_root=<tmp>/repo)
  is called
Then check_import's recorded pair is ("0\nran\n", false), the result's
  isolation is "podman", and engine.log's one line whose first element
  is "run" equals, in order: "run", "--rm", "--name", a string matching
  ^hotdocs-[0-9a-f]{12}$, "--pull=never", "--network=none",
  "--read-only", "--cap-drop=all", "--security-opt=no-new-privileges",
  "--memory=1g", "--memory-swap=1g", "--pids-limit=128", "--cpus=2",
  "--ulimit=nofile=256:256", "--userns=keep-id",
  "--volume=<R>/bundle:/sandbox/bundle:ro", "--volume=<R>/work:/sandbox/work",
  "--volume=<R>/scratch:/sandbox/scratch", "--volume=<R>/tmp:/sandbox/tmp",
  "--workdir=/sandbox", "--env=HOME=/sandbox/tmp",
  "--env=TMPDIR=/sandbox/tmp", "--env=PYTHONPATH=/sandbox/work",
  "--env=PYTHONDONTWRITEBYTECODE=1", "localhost/hotdocs-agent:<h>",
  "python", "-c", "import widget", where <R> is one absolute path
  (the same in all four) whose last part starts "hotdocs-agent-", and
  <h> is the tag from the "image inspect" line
```
