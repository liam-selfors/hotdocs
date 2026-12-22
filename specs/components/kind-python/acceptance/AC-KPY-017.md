# AC-KPY-017

Covers: R-KPY-004
Kind: generated-test

A declared upstream's distribution is a root of the closure (`D415`).
The criterion needs PyYAML installed in the Python the tests run under,
as `hotdocs`' own environment always has it, where neither `pytest` nor
any `pytest11` plugin requires it.

```gherkin
Given no lock, no pin, no gen/, and tmp_path / "hotdocs.toml" holding
  exactly '[[upstream]]\nname = "y"\ndistribution = "PyYAML"\n'
When provision(tmp_path) is called
Then ok is True, versions == envinfo(sys.executable, tmp_path, "", "PyYAML"),
  and versions["packages"]["pyyaml"] == importlib.metadata.version("PyYAML")

Given hotdocs.toml holding exactly "upstream = [" (not TOML)
When provision(tmp_path) is called
Then ok is True, versions == envinfo(sys.executable, tmp_path), and
  "pyyaml" is not a key of versions["packages"]

Given hotdocs.toml holding exactly
  '[llm]\nprovider = "claude-cli"\nmodel = "m"\n\n[[upstream]]\nname = "a"\ndistribution = "not-installed-xyz"\n\n[[upstream]]\nname = "b"\n\n[[upstream]]\nname = "y"\ndistribution = "PyYAML"\n'
When provision(tmp_path) is called
Then ok is True and
  versions == envinfo(sys.executable, tmp_path, "", "not-installed-xyz,PyYAML"),
  whose packages hold "pyyaml" and not "not-installed-xyz"

Given no hotdocs.toml
When provision(tmp_path) is called
Then versions == envinfo(sys.executable, tmp_path)
```
