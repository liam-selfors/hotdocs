# AC-KCP-005

Covers: R-KCP-004
Kind: generated-test

Which engine is chosen. `NEEDS` is the result
`{"ok": False, "reason": "container-policy needs podman >= 4.0 or docker >= 24.0", "versions": {}, "lockfile_sha256": None, "interpreter": None}`.
A fake docker's `--version` prints `Docker version 27.3.1, build 1a2b3c4`;
both fakes' `info` and `image` exit 0. Both fakes, when present, are in
the one `PATH` directory (testing.md).

```gherkin
Given PATH set to an empty directory
When provision(tmp_path) is called
Then the result is exactly NEEDS
And with only a fake podman whose --version prints
  "podman version 3.4.4", the result is exactly NEEDS
And with that podman 3.4.4 and a fake docker, the result is exactly
  {"ok": True, "reason": "", "versions": {"docker": "27.3.1"},
  "lockfile_sha256": None, "interpreter": None}, podman's calls are
  exactly [["--version"]], and docker's are exactly [["--version"],
  ["info"], ["image", "inspect", "docker.io/library/python:3.13-slim"]]
And with a fake podman printing "podman version 6.2.1", a fake docker,
  and monkeypatch.setattr(kind_container_policy, "CONTAINER_ENGINES",
  ("docker",)), the result's versions is exactly {"docker": "27.3.1"}
  and podman has no calls
```
