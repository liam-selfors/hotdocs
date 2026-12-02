# AC-KCP-006

Covers: R-KCP-004
Kind: generated-test

Each case is a fake podman (testing.md) whose `--version` prints
`podman version 6.2.1`, written afresh in its own `tmp_path`
subdirectory.

```gherkin
Given a fake podman whose info prints "Error: unable to connect to
  Podman socket" to stderr and exits 125
When provision(tmp_path) is called
Then the result is exactly {"ok": False,
  "reason": "container-policy environment: podman is not running",
  "versions": {"podman": "6.2.1"}, "lockfile_sha256": None,
  "interpreter": None}, and the calls are exactly [["--version"],
  ["info"]]
And with info exiting 0, image exiting 1, and pull printing
  "Trying to pull docker.io/library/python:3.13-slim..." to stdout and
  "Error: initializing source: no such host" then an empty line to
  stderr and exiting 125, the result is exactly {"ok": False,
  "reason": "container-policy environment: pull failed: Error: initializing source: no such host",
  "versions": {"podman": "6.2.1"}, "lockfile_sha256": None,
  "interpreter": None}
```
