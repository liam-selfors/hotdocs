# R-AGENT-011

**R-AGENT-011** — The agent MUST never read a component's criteria,
  `testing.md` or shared fixtures (`D452`): nothing under
  `<repo_root>/specs/components/<slug>/acceptance/` or its `testing.md`
  is copied into the sandbox, given in the system text or prompt, or
  reachable from a tool, and `check_import` and `run_scratch_tests` run
  with the environment `specs/architecture/agent-sandbox.md` gives, so
  `hotdocs_fixtures` is never importable there.
