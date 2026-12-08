# AC-KCP-010

Covers: R-KCP-008
Kind: generated-test

```gherkin
Given testing.md's policy.txt
When strength_sites is called on it
Then the list of each site's "description" is exactly
  ["2: --network=none removed", "3: --read-only removed",
   "4: --cap-drop=all removed",
   "5: --security-opt=no-new-privileges removed",
   "6: --memory=512m removed", "7: --memory-swap=512m removed",
   "8: --pids-limit=64 removed", "9: --cpus=1 removed",
   "10: --ulimit=nofile=256:256 removed"]
And the first site is exactly {"description": "2: --network=none removed",
  "line": 2, "option": "--network=none"}
And a file holding "--read-only\n--privileged\n" gives []
```
