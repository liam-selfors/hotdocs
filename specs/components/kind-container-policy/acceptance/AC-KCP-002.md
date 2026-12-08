# AC-KCP-002

Covers: R-KCP-002
Kind: generated-test

Files under `tmp_path`, every line ending in `\n` (`/` separates lines
below; `␠` is one space):

| File | Lines |
| --- | --- |
| `policy.txt` | testing.md's named fixture |
| `spaced.txt` | (empty) / `␠␠# note` / `␠␠--cpus=1.5␠␠` / (empty) / `--read-only` |
| `bad.txt` | `--network=host` / `--privileged` / `--memory=512M` / `--pids-limit=0` / `--ulimit=nproc=64:64` / `--volume=/:/host` / `# --tmpfs=/x` / `--memory=1g` / `--memory=2g` / `--ulimit=nofile=1:2` / `--ulimit=nofile=3:4` / `--cpus=1.` / `--pids-limit=007` / `␠␠--env=X=1` |

And `empty.txt` holding `""`, and `bytes.txt` written with
`write_bytes(b"--network=none\n\xff\n")`.

```gherkin
Given those files
When layout_errors is called on each
Then policy.txt, spaced.txt and empty.txt each give []
And bytes.txt gives exactly ["parse error: not UTF-8"]
And bad.txt gives exactly
  ["line 1: option not allowed: --network=host",
   "line 2: option not allowed: --privileged",
   "line 3: option not allowed: --memory=512M",
   "line 4: option not allowed: --pids-limit=0",
   "line 5: option not allowed: --ulimit=nproc=64:64",
   "line 6: option not allowed: --volume=/:/host",
   "line 9: duplicate --memory",
   "line 11: duplicate --ulimit=nofile",
   "line 12: option not allowed: --cpus=1.",
   "line 14: option not allowed: --env=X=1"]
```
