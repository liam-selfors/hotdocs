# AC-KCP-004

Covers: R-KCP-004
Kind: generated-test

```gherkin
Given a fake podman (testing.md) whose --version prints
  "podman version 6.2.1", whose info exits 0 and whose image exits 0
And repo_root = tmp_path / "repo", an empty directory
When provision(repo_root) is called
Then the result is exactly {"ok": True, "reason": "",
  "versions": {"podman": "6.2.1"}, "lockfile_sha256": None,
  "interpreter": None}
And podman's calls are exactly [["--version"], ["info"],
  ["image", "inspect", "docker.io/library/python:3.13-slim"]]
And repo_root is still empty
And after the fake is rewritten so that image exits 1 and pull exits 0,
  and its calls file is deleted, a second provision(repo_root) gives
  the same result with calls exactly [["--version"], ["info"],
  ["image", "inspect", "docker.io/library/python:3.13-slim"],
  ["pull", "docker.io/library/python:3.13-slim"]]
```
