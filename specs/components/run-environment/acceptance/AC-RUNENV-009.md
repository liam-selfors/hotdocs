# AC-RUNENV-009

Covers: R-RUNENV-009
Kind: generated-test

```gherkin
Given HOTDOCS_CONTAINED set to "1" and a stand-in sandbox-exec
When containment() is called with sys.platform "darwin"
Then contained is True, tool is None, note is "contained by the caller",
  prefix() is [], and sandbox-exec.log does not exist

Given a stand-in sandbox-exec that exits 0
When containment() is called with sys.platform "darwin"
Then contained is True, tool is "sandbox-exec", note is
  "contained by sandbox-exec", and sandbox-exec.log's one line ends
  with "/usr/bin/true"

Given a stand-in unshare that prints "unshare: write failed
  /proc/self/uid_map: Operation not permitted" and exits 1, and a
  stand-in bwrap that exits 0
When containment() is called with sys.platform "linux"
Then contained is True, tool is "bwrap" and note is "contained by bwrap"

Given a stand-in unshare that prints "unshare: Operation not permitted"
  and exits 1, and no bwrap
When containment() is called with sys.platform "linux"
Then contained is False, tool is None, note is "not contained: unshare
  refused: unshare: Operation not permitted; bwrap not found; installing
  bubblewrap (bwrap) may allow containment", and stderr holds the line
  "hotdocs: warning: test runs are " followed by that note, once

Given no tools at all
When containment() is called with sys.platform "darwin"
Then contained is False and note is "not contained: sandbox-exec not
  found"
```
