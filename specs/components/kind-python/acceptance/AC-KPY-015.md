# AC-KPY-015

Covers: R-KPY-005
Kind: generated-test

The exact-pin control (`D411`), offline (`testing.md` "A local
lock"). `env` is `tmp_path / ".hotdocs" / "env" / "python"`, `py` is
`str(env / "bin" / "python")`, `h` the lock's `"sha256:"` hash at each
call and `v` `platform.python_version()`.

```gherkin
Given the lock holding exactly
  f"--no-index\n--find-links {tmp_path / 'wheels'}\npytest>=0.0.1\n"
When provision(tmp_path) is called
Then the result is exactly {"ok": False,
  "reason": "python environment: requirements.lock does not pin exactly: pytest",
  "versions": {}, "interpreter": None, "lockfile_sha256": h}
And env / ".lock-sha256" holds exactly h + " " + v (the environment
  stays built)

Given the lock rewritten as
  f"--no-index\n--find-links {tmp_path / 'wheels'}\n# pinned\nPyTest==0.0.1 ; python_version >= '3'\n"
When provision(tmp_path) is called
Then ok is True, versions == envinfo(py, tmp_path, str(<the lock's path>)),
  and versions["packages"] == {"pytest": "0.0.1"}

Given that lock and tmp_path / "environments" / "python" /
  "python-version" holding "%d.%d\n" % sys.version_info[:2]
When provision(tmp_path) is called
Then ok is True and versions["python"] == "%d.%d" % sys.version_info[:2]
```
