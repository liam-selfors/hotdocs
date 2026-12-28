# AC-SURF-009

Covers: R-SURF-008
Kind: generated-test

In every message, `<n>` is the 1-based line of that use in the file as
the test wrote it (`testing.md`, "Line numbers").

```gherkin
Given a repo_root whose comp-daily-job depends_on [comp-page-views],
  gen/page-views/page_views.py defining count_views, no
  specs/components/page-views/ directory, and gen/daily-job/daily_job.py
  defining
  _load(slug), which loads
  Path(__file__).resolve().parent.parent / slug / (slug.replace('-', '_') + '.py')
  with importlib.util.spec_from_file_location, module_from_spec and
  spec.loader.exec_module and returns the module, its body holding no
  quoted slug or module name; then the module-level line
  "pv = _load('page-views')", and a function collect(tables) whose body
  is "page_views = tables['page_views']" then
  "return page_views.c.view_date, page_views.join, pv.count_views"
When check_surface("comp-daily-job", repo_root) is called
Then ok is True

Given that daily_job.py with a second function report(page_views) whose
  body is "return page_views.missing_a", and a third function total()
  whose body is "return page_views.missing_b"
When check_surface("comp-daily-job", repo_root) is called
Then findings is exactly one dependency_name finding with message
  "page-views has no missing_b, which the candidate uses at daily_job.py:<n>"
```
