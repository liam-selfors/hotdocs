# R-KCP-005

**R-KCP-005** — `asset_runner(asset_file)` MUST return a callable
`run(entry: str, args: list)`; `args` is ignored. Each call, in order:

1. An `entry` other than `"probe"` raises `AssetError("no entry
   <entry>")`.
2. It reads `asset_file` as it is at call time; when `layout_errors`
   is not empty it raises
   `AssetError("invalid layout: <its first message>")`.
3. It finds the engine (`interface/library.md`); with no usable name it
   raises `AssetError("container-policy needs podman >= 4.0 or docker
   >= 24.0")`. `info` and `image inspect` are not run.
4. It makes `<root>` with `tempfile.mkdtemp()`, holding empty
   directories `bundle`, `work` and `tmp`, writes the probe program
   (`R-KCP-007`) to `<root>/work/probe.py`, and runs exactly the
   argument list of `interface/library.md` "The probe's run command":
   `--userns=keep-id` when the engine's base name is `podman`,
   `--user=<os.getuid()>:<os.getgid()>` when it is `docker`.
5. It removes `<root>` and everything in it before returning or
   raising.

Nothing but the policy's options, in file order, comes between
`--pull=never` and the user option, and `<name>` matches
`^hotdocs-[0-9a-f]{12}$`, new on every call.
