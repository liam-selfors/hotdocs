# AC-AGENT-014

Covers: R-AGENT-011
Kind: generated-test

The marker AGENT_FIX_MARK appears only in the repository's criterion,
test spec and fixture files.

```gherkin
Given a generator stand-in, CONTAINER_ENGINES set to
  ("/nonexistent/engine",), and under <tmp>/specs/components/widget/
  the files acceptance/AC-WIDGET-001.md, testing.md and
  acceptance/fixtures/helper.py, each holding "AGENT_FIX_MARK = 1\n"
And a loop stand-in whose script is: list_files "bundle"; read_file
  each path that listed; read_file
  "../specs/components/widget/acceptance/fixtures/helper.py";
  write_file "work/widget.py" with "A = 1"; write_file
  "scratch/test_f.py" with one test that does "import hotdocs_fixtures";
  run_scratch_tests; finish
When generate_agentic(bundle for comp-widget, "m", repo_root=<tmp>,
  allow_unisolated_exec=True) is called with PYTHONPATH in the test's
  environment naming a directory that holds hotdocs_fixtures/__init__.py
Then no recorded result, and neither the system text nor the prompt,
  contains "AGENT_FIX_MARK"; the read of "../specs/..." is an error
  result starting "path not allowed:"; and run_scratch_tests' result
  does not start "0\n" and contains "hotdocs_fixtures"
```
