# AC-KPY-018

Covers: R-KPY-005
Kind: generated-test

A declared upstream may be pinned to a commit (`D415`). Nothing is
installed: the test builds the lock's environment itself, so
`provision` finds it current and starts no `venv` or `pip`.

`env` is `tmp_path / ".hotdocs" / "env" / "python"`, made with
`subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(env)], check=True)`
(a subprocess this criterion may start); `py` is
`str(env / "bin" / "python")` and
`site = next((env / "lib").glob("python*")) / "site-packages"`. Two
distributions are written there, each as one file:
`site / "pytest-0.0.1.dist-info" / "METADATA"` holding
`"Metadata-Version: 2.1\nName: pytest\nVersion: 0.0.1\n"` and
`site / "upfoo-1.2.dist-info" / "METADATA"` holding
`"Metadata-Version: 2.1\nName: upfoo\nVersion: 1.2\n"`. `SHA` is
`"0123456789abcdef0123456789abcdef01234567"`. `TOML` is
`'[[upstream]]\nname = "up"\ndistribution = "UpFoo"\n'`. After writing
each lock, the test writes `env / ".lock-sha256"` holding
`h + " " + platform.python_version()`, `h` being `"sha256:"` plus the
hex SHA-256 of the lock's bytes. Skip on Windows.

```gherkin
Given tmp_path / "hotdocs.toml" holding TOML, and the lock holding
  exactly "pytest==0.0.1\nupfoo @ git+https://example.invalid/up.git@" + SHA + "\n"
When provision(tmp_path) is called
Then ok is True, interpreter == py, and versions["packages"] ==
  {"pytest": "0.0.1", "upfoo": "1.2"}

Given the same lock and no hotdocs.toml
When provision(tmp_path) is called
Then ok is False and reason is exactly
  "python environment: requirements.lock does not pin exactly: upfoo"

Given hotdocs.toml holding TOML, and the lock holding exactly
  "pytest==0.0.1\nupfoo @ git+https://example.invalid/up.git@main\n"
When provision(tmp_path) is called
Then reason is exactly
  "python environment: requirements.lock does not pin exactly: upfoo"

Given hotdocs.toml holding TOML, and the lock holding exactly
  "pytest==0.0.1\nupfoo @ git+https://example.invalid/up.git@" + SHA[:39] + "\n"
When provision(tmp_path) is called
Then reason is the same

Given hotdocs.toml holding TOML, and the lock holding exactly
  "pytest==0.0.1\nupfoo==1.2\n"
When provision(tmp_path) is called
Then ok is True
```
