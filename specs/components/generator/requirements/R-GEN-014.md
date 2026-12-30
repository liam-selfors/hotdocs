# R-GEN-014

**R-GEN-014** — `generate` and `commit_cache` MUST load each dependency
  (`cache-manager`, `llm-endpoint`) on every call from
  `<repo_root>/gen/<slug>/` of the `repo_root` passed in, or, when that
  directory is absent, from the same path under the tool root (`D199`),
  and MUST register each loaded module in
  `sys.modules` under its load-time name *before* its code runs
  (`exec_module`) — never after, never omitted — since a module
  defining a `dataclass` looks itself up there while its class body
  runs (`D41`).
