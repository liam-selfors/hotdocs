# Testing upstream-linker

Tests import the module as `import upstream_linker` and call its
functions with a `repo_root` under pytest's `tmp_path`.

## A project

`write_project(repo_root, depends_on, toml)` writes
`repo_root / "specs" / "components" / "app" / "component.md"` holding
exactly `"---\nid: comp-app\ndepends_on: " + depends_on + "\n---\n\n# App\n"`
(`depends_on` such as `"[up:comp-foo]"`) and, when `toml` is not
`None`, `repo_root / "hotdocs.toml"` holding `toml`. `TOML_UP` is
`'[llm]\nprovider = "claude-cli"\nmodel = "m"\n\n[[upstream]]\nname = "up"\ndistribution = "upfoo"\n'`.

## The upstream environment

A criterion that names "the upstream environment" builds, with
`up = tmp_path / "up"` and `repo_root = tmp_path / "proj"`:

- the upstream's tool root: `up / "gen" / "foo" / "foo.py"` holding
  `"def double(x):\n    return 2 * x\n"`, and
  `up / "specs" / "components" / "foo" / "component.md"` holding
  `"---\nid: comp-foo\n---\n\n# Foo\n"`;
- the lock `repo_root / "environments" / "python" / "requirements.lock"`
  holding `"# none\n"` (this component never reads it);
- the environment `env = repo_root / ".hotdocs" / "env" / "python"`,
  made with
  `subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(env)], check=True)`;
  `py` is `str(env / "bin" / "python")`;
- in `site = next((env / "lib").glob("python*")) / "site-packages"`,
  the distribution `upfoo` 1.2:
  `site / "upfoo-1.2.dist-info" / "METADATA"` holding
  `"Metadata-Version: 2.1\nName: upfoo\nVersion: 1.2\n"`,
  `site / "upfoo-1.2.dist-info" / "entry_points.txt"` holding
  `"[hotdocs.projects]\nup = upfoo_entry:tool_root\n"`, and
  `site / "upfoo_entry.py"` holding
  `"def tool_root():\n    return " + repr(str(up)) + "\n"`;
- `write_project(repo_root, "[up:comp-foo]", TOML_UP)`.

These are the only subprocesses a test starts, besides running `py`
where a criterion says so. Skip the test with `pytest.skip` on Windows
(`sys.platform == "win32"`). Compare a returned `root` with
`up.resolve()`.

## The kind-python stand-in

A criterion about `sync` with a lock writes
`repo_root / "gen" / "kind-python" / "kind_python.py"`, a stand-in whose
`provision(repo_root)` appends `str(repo_root) + "\n"` to a log file
outside `repo_root`, whose path is written into the stand-in's source,
and returns `{"ok": True, "reason": "", "versions": {},
"lockfile_sha256": None, "interpreter": None}` unless the criterion
gives another result. The environment the test built is left as it is.

## Messages

Catch `upstream_linker.UpstreamError` with `pytest.raises` and compare
`str(excinfo.value)` exactly where a criterion gives the message.
