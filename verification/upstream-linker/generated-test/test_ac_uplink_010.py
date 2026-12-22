# hotdocs-criterion: sha256:9b1f9f776c39f3e9e942ad6e1ffb2fc0fadaaebcf8722243d48b9929316c6124
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import upstream_linker


SHIM = "gen/up--foo/up__foo.py"
APP = "specs/components/app/component.md"

TOML_UP = (
    '[llm]\nprovider = "claude-cli"\nmodel = "m"\n\n'
    '[[upstream]]\nname = "up"\ndistribution = "upfoo"\n'
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def findings(result):
    return [
        {"file": field(f, "file"), "message": field(f, "message")}
        for f in result
    ]


def write_project(repo_root, depends_on, toml):
    app = repo_root / "specs" / "components" / "app" / "component.md"
    app.parent.mkdir(parents=True, exist_ok=True)
    app.write_text(
        "---\nid: comp-app\ndepends_on: " + depends_on + "\n---\n\n# App\n",
        encoding="utf-8",
    )
    if toml is not None:
        (repo_root / "hotdocs.toml").write_text(toml, encoding="utf-8")


def build_upstream_environment(tmp_path):
    up = tmp_path / "up"
    repo_root = tmp_path / "proj"

    foo_code = up / "gen" / "foo" / "foo.py"
    foo_code.parent.mkdir(parents=True, exist_ok=True)
    foo_code.write_text("def double(x):\n    return 2 * x\n", encoding="utf-8")
    foo_spec = up / "specs" / "components" / "foo" / "component.md"
    foo_spec.parent.mkdir(parents=True, exist_ok=True)
    foo_spec.write_text("---\nid: comp-foo\n---\n\n# Foo\n", encoding="utf-8")

    lock = repo_root / "environments" / "python" / "requirements.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text("# none\n", encoding="utf-8")

    env = repo_root / ".hotdocs" / "env" / "python"
    env.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [sys.executable, "-m", "venv", "--without-pip", str(env)], check=True
    )
    site = next((env / "lib").glob("python*")) / "site-packages"
    site.mkdir(parents=True, exist_ok=True)
    dist_info = site / "upfoo-1.2.dist-info"
    dist_info.mkdir(parents=True, exist_ok=True)
    (dist_info / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: upfoo\nVersion: 1.2\n", encoding="utf-8"
    )
    (dist_info / "entry_points.txt").write_text(
        "[hotdocs.projects]\nup = upfoo_entry:tool_root\n", encoding="utf-8"
    )
    (site / "upfoo_entry.py").write_text(
        "def tool_root():\n    return " + repr(str(up)) + "\n", encoding="utf-8"
    )

    write_project(repo_root, "[up:comp-foo]", TOML_UP)
    return up, repo_root


def write_shim(repo_root, text):
    path = repo_root / SHIM
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def test_ac_uplink_010(tmp_path):
    if sys.platform == "win32":
        pytest.skip("upstream environment needs a POSIX venv layout")

    up, repo_root = build_upstream_environment(tmp_path)

    # 1. No shim written.
    result = upstream_linker.check(repo_root)
    assert findings(result) == [
        {"file": SHIM, "message": "run hotdocs upstream sync"}
    ]
    gen = repo_root / "gen"
    if gen.exists():
        assert [p for p in gen.rglob("*") if p.is_file()] == []

    # 2. The correct shim.
    correct = upstream_linker.shim_source("up", "upfoo", "foo")
    write_shim(repo_root, correct)
    assert findings(upstream_linker.check(repo_root)) == []

    # 3. One character appended.
    write_shim(repo_root, correct + "x")
    assert findings(upstream_linker.check(repo_root)) == [
        {"file": SHIM, "message": "run hotdocs upstream sync"}
    ]

    # 4. Correct shim again; depends_on gains an unresolvable component.
    write_shim(repo_root, correct)
    write_project(repo_root, "[up:comp-foo, up:comp-gone]", None)
    assert findings(upstream_linker.check(repo_root)) == [
        {"file": APP, "message": "up:comp-gone: upfoo 1.2 has no component comp-gone"},
        {"file": "gen/up--gone/up__gone.py", "message": "run hotdocs upstream sync"},
    ]

    # 5. depends_on back; a project component shares the upstream slug.
    write_project(repo_root, "[up:comp-foo]", None)
    write_shim(repo_root, correct)
    foo_dir = repo_root / "specs" / "components" / "foo"
    foo_dir.mkdir(parents=True, exist_ok=True)
    (foo_dir / "component.md").write_text(
        "---\nid: comp-foo\ndepends_on: []\n---\n", encoding="utf-8"
    )
    assert findings(upstream_linker.check(repo_root)) == [
        {
            "file": "specs/components/foo/component.md",
            "message": "component slug 'foo' is also a component of upstream up",
        }
    ]

    # 6. Project component removed; upstream's foo now has another id.
    shutil.rmtree(foo_dir)
    (up / "specs" / "components" / "foo" / "component.md").write_text(
        "---\nid: comp-other\n---\n\n# Foo\n", encoding="utf-8"
    )
    assert findings(upstream_linker.check(repo_root)) == [
        {"file": APP, "message": "up:comp-foo: upfoo 1.2 has no component comp-foo"}
    ]