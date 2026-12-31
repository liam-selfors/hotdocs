# AC-SURF-010

Covers: R-SURF-008
Kind: generated-test

comp-widget depends_on [comp-zed]; gen/zed/zed.py defines nothing and
there is no specs/components/zed/interface/ directory. comp-widget
implements no command line. GUARD is the four lines "try:",
"    import zed", "except ImportError:", "    zed = None". In every
message, `<n>` is the 1-based line of that use in the file as the test
wrote it (`testing.md`, "Line numbers").

```gherkin
Given a widget.py of GUARD at module level, then a function
  guarded() whose body is "return zed.gone_a", a function
  local(tables) whose body is "zed = tables['zed']" then
  "return zed.gone_b", and a function given(zed) whose body is
  "return zed.gone_c"
When check_surface("comp-widget", repo_root) is called
Then findings is exactly one dependency_name finding with message
  "zed has no gone_a, which the candidate uses at widget.py:<n>"

Given instead a widget.py holding at module level "try:",
  "    import zed as z", "except ImportError:", "    z = None", then a
  function guarded() whose body is "return z.gone_a" and a function
  local(tables) whose body is "z = tables['z']" then "return z.gone_b"
When check_surface("comp-widget", repo_root) is called
Then findings is exactly one dependency_name finding with message
  "zed has no gone_a, which the candidate uses at widget.py:<n>"

Given instead a widget.py with no module-level import of zed, a
  function inside() whose body is GUARD then "return zed.gone_a", a
  function renamed() whose body is GUARD with "zed as z" imported and
  "z = None", then "return z.gone_b", and a function other(tables)
  whose body is "z = tables['z']" then "return z.gone_c"
When check_surface("comp-widget", repo_root) is called
Then findings is exactly, in order, two dependency_name findings with
  messages "zed has no gone_a, which the candidate uses at
  widget.py:<n>" and "zed has no gone_b, which the candidate uses at
  widget.py:<n>"
```
