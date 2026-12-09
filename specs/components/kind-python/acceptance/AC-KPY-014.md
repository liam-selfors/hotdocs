# AC-KPY-014

Covers: R-KPY-004
Kind: generated-test

The reachable scope (`D410`). `pyyaml_installed` is whether
`importlib.metadata.version("PyYAML")` succeeds; the criterion needs it
installed in the Python the tests run under, as `hotdocs`' own
environment always has it.

```gherkin
Given no lock and no pin, and tmp_path / "gen" / "a" / "a.py" holding
  exactly "import os\nfrom . import b\n"
And tmp_path / "gen" / "a" / "__pycache__" / "x.py" holding exactly
  "import yaml\n"
And tmp_path / "gen" / "bad.py" holding exactly "import yaml\ndef (\n"
When provision(tmp_path) is called
Then ok is True, versions == envinfo(sys.executable, tmp_path), and
  "pyyaml" is not a key of versions["packages"] (no file that parses
  imports it outside __pycache__)

Given, in addition, tmp_path / "gen" / "c" / "c.py" holding exactly
  "def f():\n    import yaml.constructor\n"
When provision(tmp_path) is called
Then ok is True, versions == envinfo(sys.executable, tmp_path), and,
  pyyaml_installed being true, versions["packages"]["pyyaml"] ==
  importlib.metadata.version("PyYAML")
And the key set of versions["packages"] is the earlier key set plus
  "pyyaml" and whatever PyYAML's own requirements reach
```
