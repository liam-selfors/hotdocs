# hotdocs-criterion: sha256:16df4c7e470a37fbaadb6c3489f24e778da20718bbd11186911575045cd4ab87
import sys
from pathlib import Path

import pytest

import generator


COMPONENT_ID = "comp-widget-maker"

DEFINITION_SECTIONS = [
    "Layout",
    "Environment",
    "Surface",
    "Running criteria",
    "Strength check",
    "Test author guidance",
    "Generator guidance",
]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def unpack(result):
    category, messages = result
    return category, list(messages)


def component_md(kind):
    return (
        "---\n"
        "id: comp-widget-maker\n"
        "title: Widget Maker\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "sealed: false\n"
        "assets: [" + kind + ":static/app.txt]\n"
        "---\n"
        "\n"
        "# Widget Maker\n"
    )


def fake_definition():
    text = "# Fake\n\n"
    for title in DEFINITION_SECTIONS:
        text += "## " + title + "\n" + "x\n\n"
    return text


def fake_adapter_source(log=None):
    src = "from pathlib import Path\n\n"
    if log is not None:
        src += "LOG = " + repr(str(log)) + "\n\n"
    src += 'KIND = "fake"\n\n\n'
    src += "def layout_errors(asset_file):\n"
    src += '    return ["bad"] if "bad" in Path(asset_file).read_text(encoding="utf-8") else []\n\n\n'
    src += "def provision(repo_root):\n"
    if log is not None:
        src += '    with open(LOG, "a", encoding="utf-8") as f:\n'
        src += '        f.write("fake\\n")\n'
    src += '    if (Path(repo_root) / "NO_ENV").exists():\n'
    src += '        return {"ok": False, "reason": "fake needs fakeprog >= 2", "versions": {}, "lockfile_sha256": None}\n'
    src += '    return {"ok": True, "reason": "", "versions": {"fakeprog": "2.0.0"}, "lockfile_sha256": None}\n'
    return src


def python_adapter_source(log=None):
    src = "from pathlib import Path\n\n"
    if log is not None:
        src += "LOG = " + repr(str(log)) + "\n\n"
    src += 'KIND = "python"\n\n\n'
    src += "def layout_errors(code_dir):\n"
    src += '    return ["bad.py:1: SyntaxError: x"] if (Path(code_dir) / "bad.py").exists() else []\n\n\n'
    src += "def provision(repo_root):\n"
    if log is not None:
        src += '    with open(LOG, "a", encoding="utf-8") as f:\n'
        src += '        f.write("python\\n")\n'
    src += '    return {"ok": True, "reason": "", "versions": {"python": "3.12"}, "lockfile_sha256": None, "interpreter": "/fake/python"}\n'
    return src


def make_repo(repo_root, kind="fake", component=True, log=None):
    repo_root.mkdir(parents=True, exist_ok=True)
    py = repo_root / "gen" / "kind-python" / "kind_python.py"
    py.parent.mkdir(parents=True, exist_ok=True)
    py.write_text(python_adapter_source(log), encoding="utf-8")
    if not component:
        return repo_root
    comp = repo_root / "specs" / "components" / "widget-maker" / "component.md"
    comp.parent.mkdir(parents=True, exist_ok=True)
    comp.write_text(component_md(kind), encoding="utf-8")
    definition = repo_root / "specs" / "architecture" / "asset-kind-fake.md"
    definition.parent.mkdir(parents=True, exist_ok=True)
    definition.write_text(fake_definition(), encoding="utf-8")
    adapter = repo_root / "gen" / "kind-fake" / "kind_fake.py"
    adapter.parent.mkdir(parents=True, exist_ok=True)
    adapter.write_text(fake_adapter_source(log), encoding="utf-8")
    return repo_root


def snapshot(root):
    return sorted(
        str(p.relative_to(root))
        for p in root.rglob("*")
        if "__pycache__" not in p.relative_to(root).parts
    )


@pytest.fixture(autouse=True)
def no_bytecode(monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)


def test_undeclared_files_sorted_and_nothing_written(tmp_path):
    repo_root = make_repo(tmp_path / "repo")
    before = snapshot(repo_root)
    files = {"widget_maker.py": "", "static/app.txt": "ok", "b.md": "", "a.json": ""}
    result = generator.check_assets(COMPONENT_ID, files, repo_root=repo_root)
    assert unpack(result) == (
        "malformed_layout",
        ["undeclared file: a.json", "undeclared file: b.md"],
    )
    assert snapshot(repo_root) == before


def test_package_layout_passes(tmp_path):
    repo_root = make_repo(tmp_path / "repo")
    files = {"widget_maker/__init__.py": "", "static/app.txt": "ok"}
    result = generator.check_assets(COMPONENT_ID, files, repo_root=repo_root)
    assert unpack(result) == (None, [])


def test_python_layout_errors(tmp_path):
    repo_root = make_repo(tmp_path / "repo")
    files = {"widget_maker.py": "", "bad.py": "", "static/app.txt": "ok"}
    result = generator.check_assets(COMPONENT_ID, files, repo_root=repo_root)
    assert unpack(result) == ("malformed_layout", ["bad.py:1: SyntaxError: x"])


def test_declared_asset_layout_errors_come_first(tmp_path):
    repo_root = make_repo(tmp_path / "repo")
    files = {"widget_maker.py": "", "bad.py": "", "static/app.txt": "bad"}
    result = generator.check_assets(COMPONENT_ID, files, repo_root=repo_root)
    assert unpack(result) == ("malformed_layout", ["static/app.txt: bad"])


def test_missing_asset(tmp_path):
    repo_root = make_repo(tmp_path / "repo")
    files = {"widget_maker.py": ""}
    result = generator.check_assets(COMPONENT_ID, files, repo_root=repo_root)
    assert unpack(result) == ("missing_asset", ["missing asset: static/app.txt"])


def test_bare_repo_root_has_no_assets(tmp_path):
    repo_root = make_repo(tmp_path / "repo", component=False)
    files = {"widget_maker.py": ""}
    result = generator.check_assets(COMPONENT_ID, files, repo_root=repo_root)
    assert unpack(result) == (None, [])


def test_check_asset_environment(tmp_path):
    log = tmp_path / "provision.log"
    repo_root = make_repo(tmp_path / "repo", log=log)

    result = generator.check_asset_environment(COMPONENT_ID, repo_root=repo_root)
    assert unpack(result) == (None, [])
    lines = log.read_text(encoding="utf-8").splitlines()
    assert lines == ["python", "fake"]

    log.write_text("", encoding="utf-8")
    (repo_root / "NO_ENV").write_text("", encoding="utf-8")
    result = generator.check_asset_environment(COMPONENT_ID, repo_root=repo_root)
    assert unpack(result) == ("environment", ["fake needs fakeprog >= 2"])
    lines = log.read_text(encoding="utf-8").splitlines()
    assert lines and lines[0] == "python"
    assert "fake" in lines
    assert lines.index("python") < lines.index("fake")


def test_check_asset_environment_unknown_kind(tmp_path):
    log = tmp_path / "provision.log"
    repo_root = make_repo(tmp_path / "repo", kind="nosuchkind", log=log)
    result = generator.check_asset_environment(COMPONENT_ID, repo_root=repo_root)
    assert unpack(result) == ("environment", ["unknown asset kind: nosuchkind"])
    lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    assert lines and lines[0] == "python"