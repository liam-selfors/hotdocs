# AC-SURF-004

Covers: R-SURF-004
Kind: generated-test

In every message, `<n>` is the 1-based line of that use in the file as
the test wrote it (`testing.md`, "Line numbers").

```gherkin
Given a repo_root whose comp-widget depends_on [comp-zed, comp-alpha],
  each with a module defining nothing and no interface/ directory, an
  interface/library.md for comp-widget with the line
  "Implements: `specs/architecture/cli-conventions.md`", and a widget.py
  holding, at module level, "try:", "    import zed", "except
  ImportError:", "    zed = None", the same four lines for alpha, a
  function use() using zed.b, zed.a and alpha.c, each on its own line,
  and a main(argv) that prints nothing and returns 0
When check_surface("comp-widget", repo_root) is called
Then findings' kinds and messages are, in order: dependency_name
  "zed has no a, which the candidate uses at widget.py:<n>",
  dependency_name "zed has no b, which the candidate uses at
  widget.py:<n>", dependency_name "alpha has no c, which the candidate
  uses at widget.py:<n>", then cli_usage "exit 0, no usage error line";
  and to_dict()["ok"] is False
```
