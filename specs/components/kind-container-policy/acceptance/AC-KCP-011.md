# AC-KCP-011

Covers: R-KCP-009
Kind: generated-test

```gherkin
Given tmp_path / "p.txt" written with write_bytes as
  b"--read-only\r\n# keep\r\n  --cpus=1  \r\n--pids-limit=64"
And sites = strength_sites(that path), whose descriptions are exactly
  ["1: --read-only removed", "3: --cpus=1 removed",
   "4: --pids-limit=64 removed"]
When apply_site(that path, sites[1]) is called
Then the file's bytes are exactly
  b"--read-only\r\n# keep\r\n--pids-limit=64"
And apply_site(that path, {"description": "x", "line": 2,
  "option": "--read-only"}) raises ValueError, as does one with
  "line" 9 and "option" "--read-only", each leaving the file's bytes
  unchanged
```
