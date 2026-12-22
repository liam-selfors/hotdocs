# AC-DRV-017

Covers: R-DRV-005
Kind: generated-test

A repo_root under tmp_path holds .hotdocs/env/driver-browser/bin/python,
an executable stand-in script that appends its arguments as one line to
calls.txt beside it. Given `-m playwright --version` it prints
"Version 1.64.1" and exits 0; given `-m playwright install chromium` it
exits 0. Run with the adapter's helper script and `version`, it does
what each scenario says. Given any other arguments it writes nothing
and exits 0.

```gherkin
Given the stand-in, run with the helper and version, writes to stderr
  the lines "Traceback (most recent call last):",
  "TimeoutError: BrowserType.launch: Timeout 120000ms exceeded.", "{",
  "  code: 'ETIMEDOUT'" and "}", and exits 1
When provision(repo_root) is called
Then its report is ok false, versions {}, lockfile_sha256 None and
  reason "browser environment: launching chromium failed:
  code: 'ETIMEDOUT'", and no line of calls.txt holds "install chromium"

Given instead it writes only "}" to stderr and exits 1
When provision(repo_root) is called
Then the reason is "browser environment: launching chromium failed:
  exit code 1"

Given instead it exits 3 with no output on its first run with the
  helper and version, and on its second prints "130.0.6723.31" and
  exits 0
When provision(repo_root) is called
Then the report is ok true with versions {"playwright": "1.64.1",
  "chromium": "130.0.6723.31"}, and calls.txt holds "install chromium"
  on exactly one line, after the first helper call
```
