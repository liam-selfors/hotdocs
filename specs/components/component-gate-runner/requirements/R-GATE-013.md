# R-GATE-013

**R-GATE-013** — A run that ends `blocked` MUST leave
  `<repo_root>/gen/<slug>/` and `<repo_root>/verification/<slug>/`
  exactly as they were before it (`D421`), so a dependent never loads
  code that failed. On a non-sealed miss, after `check_provenance` and
  before `R-GATE-012`'s deletions or any other call, it copies both
  directories, when they exist, to a temporary location. When the
  result is `blocked`, after every other call, it replaces
  `<repo_root>/.hotdocs/failed/<component_id>/` with the run's final
  `gen/<slug>/` and `verification/<slug>/`, as `gen/` and
  `verification/` there, for inspection, then puts back each directory
  as copied, removing one that did not exist before. A run that is not
  `blocked`, a short-circuiting hit and a sealed component change
  neither directory this way. The temporary copies are removed in every
  case.
