# AC-RUNENV-010

Covers: R-RUNENV-010
Kind: generated-test

`<bin>/<tool>` is `str(bin / "<tool>")`, the stand-in's path as
`shutil.which` returns it. `SIGNALS` is the profile
`(version 1)(allow default)(deny signal)(allow signal (target same-sandbox))(allow process-exec (with no-sandbox) (literal "/bin/ps"))`.

```gherkin
Given a stand-in sandbox-exec that exits 0, and a directory job under
  pytest's tmp_path
When containment() is called with sys.platform "darwin"
Then prefix() is [<bin>/sandbox-exec, "-p", SIGNALS], and
  prefix(writable=job) is [<bin>/sandbox-exec, "-p", SIGNALS + "(deny
  file-write*)(allow file-write* (subpath \"<real path of job>\")
  (literal \"/dev/null\") (literal \"/dev/tty\") (literal
  \"/dev/dtracehelper\") (regex #\"^/dev/fd/\") (regex
  #\"^/dev/ttys\"))"], the second argument one string with no line
  breaks

Given a stand-in unshare that exits 0
When containment() is called with sys.platform "linux"
Then prefix() and prefix(writable=job) are both [<bin>/unshare, "--user",
  "--map-current-user", "--pid", "--fork", "--mount", "--mount-proc"]

Given a stand-in unshare that exits 1 and a stand-in bwrap that exits 0
When containment() is called with sys.platform "linux"
Then prefix() is [<bin>/bwrap, "--unshare-pid", "--die-with-parent",
  "--dev-bind", "/", "/", "--proc", "/proc"]
```
