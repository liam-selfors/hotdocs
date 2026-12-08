# Testing kind-container-policy

Tests import the module as `import kind_container_policy` and call its
functions directly; this component's own tests never use an
`asset_runner` fixture. All criteria are `kind: generated-test`.

Fixtures: write each policy with `path.write_text(text,
encoding="utf-8")` (or `write_bytes` where a criterion gives bytes)
under pytest's `tmp_path`, exactly as the criterion shows it, every
line ending in `\n` unless the criterion gives bytes, and pass the
`Path`.

Named fixture `policy.txt`, these ten lines:

```
# hotdocs sandbox policy
--network=none
--read-only
--cap-drop=all
--security-opt=no-new-privileges
--memory=512m
--memory-swap=512m
--pids-limit=64
--cpus=1
--ulimit=nofile=256:256
```

Catch failures with `pytest.raises(kind_container_policy.AssetError)`
and compare `str(excinfo.value)` exactly where a criterion gives the
message. Compare results with `==` against the exact values given.

## Two tiers

**Fake engine** (every criterion that says so). Layout, surface,
strength sites, `apply_site` and guidance need no engine at all.

A fake engine is a shell script in a directory `fake = tmp_path /
"bin"`, named `podman` or `docker`, `chmod` `0o755`. `PATH` is set to
that directory alone with `monkeypatch.setenv("PATH", str(fake))`, so
nothing else is found; the module looks engines up at call time. The
script uses only shell builtins and absolute paths. It first records
its arguments, one per line, then a line `----`, appended to
`<fake>/<its name>.calls`, then answers by its first argument:

```
#!/bin/sh
for a in "$@"; do printf '%s\n' "$a" >> '<fake>/podman.calls'; done
printf '%s\n' '----' >> '<fake>/podman.calls'
case "$1" in
  --version) printf '%s\n' 'podman version 6.2.1' ;;
  info) exit 0 ;;
  image) exit 0 ;;
esac
exit 0
```

Each criterion states what each first argument prints (to stdout unless
it says stderr, with `>&2`) and its exit status; one it does not state
prints nothing and exits 0. A test reads the calls back as a list of
argument lists by splitting the file's lines at each `----` line; a file
that does not exist means no call. A fake that must outlive the time
limit uses `exec /bin/sleep 5`, so killing it closes its output.

**Real engine** (`AC-KCP-013`, `AC-KCP-014`). These run `podman` or
`docker` as installed, with `PATH` unchanged. Each first calls
`kind_container_policy.provision(tmp_path)` and asserts its `ok` is
`True` (it pulls the probe image when missing). With no engine
installed or running, the assertion or the probe's `AssetError` fails
the test: never `pytest.skip`, `pytest.mark.skipif` or `importorskip`.
A probe takes about a second; call it once per policy.
