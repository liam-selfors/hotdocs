# AC-KCP-009

Covers: R-KCP-006
Kind: generated-test

Each case: `tmp_path / "p.txt"` holding `"--read-only\n"`, a fake
podman (testing.md) whose `--version` prints `podman version 6.2.1`,
with the `run` answer below, and `run = asset_runner(<p.txt's path>)`.

| `run` answer | `run("probe", [])` raises `AssetError` with str |
| --- | --- |
| stdout `partial`; stderr `Error: crun: cannot set swap limit` then an empty line; exit 126 | `Error: crun: cannot set swap limit` |
| stdout `out-line`; exit 3 | `out-line` |
| nothing; exit 3 | `podman exited 3` |
| stdout `not json`; exit 0 | `probe printed no JSON` |
| stdout `[1, 2]`; exit 0 | `probe printed no JSON` |

```gherkin
Given each case in the table
When run("probe", []) is called
Then it raises AssetError with exactly the str its row gives
And with monkeypatch.setattr(kind_container_policy, "TIMEOUT_SECONDS", 1)
  and a run answer of exec /bin/sleep 5, run("probe", []) raises
  AssetError "timed out after 1 seconds" within 4 seconds of wall time
And podman's last call is then exactly ["rm", "--force", <name>], <name>
  being the argument after "--name" in the run call before it
And the run call's <root> (testing.md, as AC-KCP-007 reads it: the text
  between "--volume=" and "/bundle:") no longer exists
```
