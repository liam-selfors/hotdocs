# R-AGENT-004

**R-AGENT-004** — `check_import` and `run_scratch_tests` MUST run their
  commands exactly as `specs/architecture/agent-sandbox.md`'s Running
  code section says: in a container from the first usable engine of
  `CONTAINER_ENGINES`, with the agent image and the container-policy
  run command, the policy read from `sandbox/policy.txt` beside the
  module at the time of the run, `<root>`'s four directories mounted and
  nothing else, and the 60-second limit, after which the container is
  removed with `<engine> rm --force <name>`. `<name>` is `hotdocs-` and
  `secrets.token_hex(6)`, 12 lowercase hex digits, new for each run. With no engine usable they
  MUST refuse unless `allow_unisolated_exec` is true, then running on
  the host with the section's environment and limits. The result's
  `isolation` is the level used by the last such run, or, when none ran,
  the level one would have used.
