# AC-KCP-003

Covers: R-KCP-003
Kind: generated-test

```gherkin
Given testing.md's policy.txt, tmp_path / "one.txt" holding
  "# only\n--read-only\n", and tmp_path / "bad.txt" holding
  "--read-only\n--privileged\n"
When surface is called on each
Then policy.txt gives exactly {"names": ["--cap-drop", "--cpus",
  "--memory", "--memory-swap", "--network", "--pids-limit",
  "--read-only", "--security-opt", "--ulimit=nofile"]}
And one.txt gives exactly {"names": ["--read-only"]}
And bad.txt gives exactly {"names": []}
```
