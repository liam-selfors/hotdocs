# AC-KPY-006

Covers: R-KPY-004
Kind: generated-test

```gherkin
Given tmp_path with no environments/python/requirements.lock and no gen
When provision(tmp_path) is called
Then the result is exactly {"ok": True, "reason": "",
  "versions": envinfo(sys.executable, tmp_path),
  "lockfile_sha256": None, "interpreter": sys.executable}
  (envinfo as testing.md states; versions["python"] ==
  platform.python_version())
And versions["packages"] is a dict whose keys are sorted, holding
  "pytest" with the value importlib.metadata.version("pytest"), and
  holding neither "pip" nor "setuptools" unless pytest's own
  requirements or a pytest11 plugin reach them
And tmp_path is still empty afterwards
```
