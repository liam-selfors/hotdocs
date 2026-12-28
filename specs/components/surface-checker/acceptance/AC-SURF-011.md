# AC-SURF-011

Covers: R-SURF-002
Kind: generated-test

comp-widget depends_on [comp-zed]; gen/zed/zed.py defines nothing and
there is no specs/components/zed/interface/ directory. comp-widget
implements no command line. `<n>` is worked out as `testing.md`'s "Line
numbers" says.

```gherkin
Given gen/widget/widget.py starting "try:", "    import zed",
  "except ImportError:", "    zed = None", then three functions that
  each use zed.gone_a, on three different lines
When check_surface("comp-widget", repo_root) is called
Then findings is exactly one dependency_name finding with message
  "zed has no gone_a, which the candidate uses at widget.py:<n>", `<n>`
  the lowest of those three lines

Given also gen/widget/sub/early.py starting "import zed", whose only
  use is zed.gone_a, inside a function
When check_surface("comp-widget", repo_root) is called
Then that one finding's message ends "at sub/early.py:<n>", `<n>` the
  line of the use in that file
```
