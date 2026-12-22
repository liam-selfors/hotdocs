# R-GATE-015

**R-GATE-015** — On a non-sealed component, right after
  `check_provenance` returns, on a hit or a miss and before any other
  call, `run_component_gates` MUST delete each file
  `<repo_root>/verification/<slug>/generated-test/test_<x>.py` whose
  `<x>` is no generated-test criterion's id lowercased with `-` as `_`
  (`D447`). A generated-test criterion is a file
  `specs/components/<slug>/acceptance/<id>.md` holding a line that,
  stripped, is `Kind: generated-test`, as in `R-GATE-012`. Other files
  in that directory are kept. The result's `removed_tests` MUST list the
  deleted files' repo-relative paths, sorted, `[]` when none; for a
  sealed component nothing is deleted and it is `[]`. `R-GATE-012`
  deletes only the tests of the criteria `reauthor` names, nothing when
  it is `None` or `[]`.
