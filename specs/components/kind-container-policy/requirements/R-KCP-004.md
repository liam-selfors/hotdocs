# R-KCP-004

**R-KCP-004** — `provision(repo_root)` MUST return a `ProvisionResult`,
never raising, reading and writing nothing under `repo_root`, by these
steps in order (`interface/library.md`, "Finding the engine" and
"Engine processes"):

1. Find the engine. With no usable name: `ok` false, `reason`
   `container-policy needs podman >= 4.0 or docker >= 24.0`,
   `versions` `{}`.
2. Run `<found path> info`. A non-zero exit: `ok` false, `reason`
   `container-policy environment: <engine> is not running`.
3. Run `<found path> image inspect docker.io/library/python:3.13-slim`.
   When it exits 0, nothing is pulled. Otherwise run
   `<found path> pull docker.io/library/python:3.13-slim`; a non-zero
   exit gives `ok` false, `reason`
   `container-policy environment: pull failed: <its last line>`, and a
   timeout `container-policy environment: pull failed: timed out after
   600 seconds`.
4. Otherwise `ok` true, `reason` `""`.

From step 2 on, `versions` is `{<engine>: <version>}`. `lockfile_sha256`
and `interpreter` are always `None`. No other command runs.
