# AC-KCP-007

Covers: R-KCP-005
Kind: generated-test

```gherkin
Given testing.md's policy.txt and a fake podman whose --version prints
  "podman version 6.2.1" and whose run prints "starting" and then
  {"network": false, "uid": 7} to stdout and exits 0
And run = asset_runner(<policy.txt's path>)
When run("probe", []) is called twice
Then each call returns exactly {"network": False, "uid": 7}
And podman's calls are exactly four: ["--version"], a run, ["--version"],
  a run (no info, image or pull)
And each run's argument list is exactly
  ["run", "--rm", "--name", <name>, "--pull=never",
   "--network=none", "--read-only", "--cap-drop=all",
   "--security-opt=no-new-privileges", "--memory=512m",
   "--memory-swap=512m", "--pids-limit=64", "--cpus=1",
   "--ulimit=nofile=256:256", "--userns=keep-id",
   "--volume=<root>/bundle:/sandbox/bundle:ro",
   "--volume=<root>/work:/sandbox/work",
   "--volume=<root>/tmp:/sandbox/tmp", "--workdir=/sandbox",
   "--env=HOME=/sandbox/tmp", "--env=TMPDIR=/sandbox/tmp",
   "docker.io/library/python:3.13-slim", "python",
   "/sandbox/work/probe.py"]
  where <root> is the text between "--volume=" and "/bundle:" of that
  run's first volume argument
And each <name> matches ^hotdocs-[0-9a-f]{12}$ and the two differ
And each <root>'s parent directory equals tempfile.gettempdir(), the
  two <root>s differ, and neither exists after run returns
```
