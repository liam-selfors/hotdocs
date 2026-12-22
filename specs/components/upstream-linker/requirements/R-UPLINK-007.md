# R-UPLINK-007

**R-UPLINK-007** — `sync(repo_root)` MUST, in this order, stopping at
  the first `UpstreamError`:

  1. call `load_upstreams`;
  2. when `<repo_root>/environments/python/requirements.lock` is a
     file, load `kind-python` (`interface/library.md`) and call its
     `provision(repo_root)`, which builds the lock's environment the
     way `verify` does (`D344`); a result whose `ok` is false raises
     `UpstreamError(<its reason>)`. With no lock, `kind-python` is not
     loaded;
  3. when an upstream is declared, call `resolve(repo_root)`, so a
     missing or broken upstream is reported before anything is written;
  4. for each id of `qualified_dependencies(repo_root)` in order that
     is not usable (`R-UPLINK-006`), raise `UpstreamError` with step
     3's message of `R-UPLINK-006` for that id;
  5. write each expected shim (`R-UPLINK-006`, step 7) whose file is
     missing or does not hold exactly the expected text, creating its
     directory, as UTF-8 with `\n` line ends;
  6. remove, with everything in it, each directory directly under
     `<repo_root>/gen/` whose name contains `--` and is not an expected
     shim's directory.

  It returns `{"written": [...], "removed": [...]}`: the shim paths
  step 5 wrote and the `gen/<name>` directories step 6 removed, each
  list sorted. A shim already current is not rewritten and is in
  neither list, so a second `sync` returns two empty lists. `main`
  MUST implement `interface/cli.md` exactly.
