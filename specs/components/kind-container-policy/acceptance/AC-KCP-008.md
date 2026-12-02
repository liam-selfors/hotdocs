# AC-KCP-008

Covers: R-KCP-005
Kind: generated-test

```gherkin
Given tmp_path / "p.txt" holding "--network=none\n--read-only\n" and a
  fake docker (testing.md) whose --version prints
  "Docker version 27.3.1, build 1a2b3c4" and whose run prints {"a": 1}
  and exits 0
And run = asset_runner(<p.txt's path>)
When run("probe", []) is called
Then it returns exactly {"a": 1}, and the run call's argument list,
  after "--pull=never", continues exactly "--network=none",
  "--read-only", f"--user={os.getuid()}:{os.getgid()}",
  "--volume=<root>/bundle:/sandbox/bundle:ro", and holds no
  "--userns=keep-id"
And run("shell", []) raises AssetError "no entry shell" and adds no
  call to docker's calls
And after p.txt is rewritten to "--privileged\n", run("probe", [])
  raises AssetError
  "invalid layout: line 1: option not allowed: --privileged"
And with p.txt rewritten to "--read-only\n" and PATH set to an empty
  directory, run("probe", []) raises AssetError
  "container-policy needs podman >= 4.0 or docker >= 24.0"
```
