# hotdocs-criterion: sha256:36dae59f25e33e929ecb60f8909023c8a58110c1a31546b26f0b25f2eee53568
"""AC-GEN-026: check_assets and check_asset_environment (R-GEN-021)."""

import sys
from pathlib import Path

import pytest

import generator


COMPONENT_ID = "comp-widget-maker"

SECTIONS = [
    "Layout",
    "Environment",
    "Surface",
    "Running criteria",
    "Strength check",
    "Test author guidance",
    "Generator guidance",
]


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
    text = "# Fake\n"
    for name in SECTIONS:
        text += "\n## " + name + "\n\nx\n"
    return text


def fake_adapter_source(log_path):
    src = "from pathlib import Path\n\n"
    src += 'KIND = "fake"\n\n\n'
    src += "def layout_errors(asset_file):\n"
    src += '    return ["bad"] if "bad" in Path(asset_file).read_text(encoding="utf-8") else []\n\n\n'
    src += "def provision(repo_root):\n"
    if log_path is not None:
        src += "    with open(" + repr(str(log_path)) + ', "a", encoding="utf-8") as fh:\n'
        src += '        fh.write("fake\\n")\n'
    src += '    if (Path(repo_root) / "NO_ENV").exists():\n'
    src += '        return {"ok": False, "reason": "fake needs fakeprog >= 2", "versions": {}, "lockfile_sha256": None}\n'
    src += '    return {"ok": True, "reason": "", "versions": {"fakeprog": "2.0.0"}, "lockfile_sha256": None}\n'
    return src


def python_adapter_source(log_path):
    src = "from pathlib import Path\n\n"
    src += 'KIND = "python"\n\n\n'
    src += "def layout_errors(code_dir):\n"
    src += '    return ["bad.py:1: SyntaxError: x"] if (Path(code_dir) / "bad.py").exists() else []\n\n\n'
    src += "def provision(repo_root):\n"
    if log_path is not None:
        src += "    with open(" + repr(str(log_path)) + ', "a", encoding="utf-8") as fh:\n'
        src += '        fh.write("python\\n")\n'
    src += '    return {"ok": True, "reason": "", "versions": {"python": "3.12"}, "lockfile_sha256": None, "interpreter": "/fake/python"}\n'
    return src


def plant(repo_root, kind="fake", log_path=None):
    repo_root.mkdir(parents=True, exist_ok=True)
    comp = repo_root / "specs" / "components" / "widget-maker"
    comp.mkdir(parents=True, exist_ok=True)
    (comp / "component.md").write_text(component_md(kind), encoding="utf-8")
    arch = repo_root / "specs" / "architecture"
    arch.mkdir(parents=True, exist_ok=True)
    (arch / "asset-kind-fake.md").write_text(fake_definition(), encoding="utf-8")
    fake_dir = repo_root / "gen" / "kind-fake"
    fake_dir.mkdir(parents=True, exist_ok=True)
    (fake_dir / "kind_fake.py").write_text(fake_adapter_source(log_path), encoding="utf-8")
    py_dir = repo_root / "gen" / "kind-python"
    py_dir.mkdir(parents=True, exist_ok=True)
    (py_dir / "kind_python.py").write_text(python_adapter_source(log_path), encoding="utf-8")
    return repo_root


def snapshot(root):
    out = {}
    for p in sorted(Path(root).rglob("*")):
        rel = p.relative_to(root)
        if "__pycache__" in rel.parts:
            continue
        if p.is_file():
            out[rel.as_posix()] = p.read_bytes()
        else:
            out[rel.as_posix()] = None
    return out


def pair(result):
    category, messages = result
    return (category, list(messages))


@pytest.fixture(autouse=True)
def _no_bytecode(monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)


def test_undeclared_files_sorted_and_nothing_written(tmp_path):
    repo_root = plant(tmp_path / "repo")
    before = snapshot(repo_root)
    files = {"widget_maker.py": "", "static/app.txt": "ok", "b.md": "", "a.json": ""}
    result = generator.check_assets(COMPONENT_ID, files, repo_root=repo_root)
    assert pair(result) == (
        "malformed_layout",
        ["undeclared file: a.json", "undeclared file: b.md"],
    )
    assert snapshot(repo_root) == before


def test_package_layout_passes(tmp_path):
    repo_root = plant(tmp_path / "repo")
    files = {"widget_maker/__init__.py": "", "static/app.txt": "ok"}
    result = generator.check_assets(COMPONENT_ID, files, repo_root=repo_root)
    assert pair(result) == (None, [])


def test_python_layout_errors_and_declared_assets_first(tmp_path):
    repo_root = plant(tmp_path / "repo")
    files = {"widget_maker.py": "", "bad.py": "", "static/app.txt": "ok"}
    result = generator.check_assets(COMPONENT_ID, files, repo_root=repo_root)
    assert pair(result) == ("malformed_layout", ["bad.py:1: SyntaxError: x"])

    files_bad = {"widget_maker.py": "", "bad.py": "", "static/app.txt": "bad"}
    result = generator.check_assets(COMPONENT_ID, files_bad, repo_root=repo_root)
    assert pair(result) == ("malformed_layout", ["static/app.txt: bad"])


def test_missing_asset(tmp_path):
    repo_root = plant(tmp_path / "repo")
    files = {"widget_maker.py": ""}
    result = generator.check_assets(COMPONENT_ID, files, repo_root=repo_root)
    assert pair(result) == ("missing_asset", ["missing asset: static/app.txt"])


def test_bare_repo_root_no_component_md(tmp_path):
    repo_root = tmp_path / "bare"
    repo_root.mkdir()
    files = {"widget_maker.py": ""}
    result = generator.check_assets(COMPONENT_ID, files, repo_root=repo_root)
    assert pair(result) == (None, [])


def test_check_asset_environment(tmp_path):
    log_path = tmp_path / "provision.log"
    repo_root = plant(tmp_path / "repo", log_path=log_path)

    result = generator.check_asset_environment(COMPONENT_ID, repo_root=repo_root)
    assert pair(result) == (None, [])
    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert lines == ["python", "fake"]

    (repo_root / "NO_ENV").write_text("", encoding="utf-8")
    result = generator.check_asset_environment(COMPONENT_ID, repo_root=repo_root)
    assert pair(result) == ("environment", ["fake needs fakeprog >= 2"])
    lines = log_path.read_text(encoding="utf-8").splitlines()
    second = lines[2:]
    assert second, "provision was not called on the second check"
    assert second[0] == "python"
    assert "fake" in second


def test_check_asset_environment_unknown_kind(tmp_path):
    log_path = tmp_path / "provision.log"
    repo_root = plant(tmp_path / "repo", kind="nosuchkind", log_path=log_path)
    result = generator.check_asset_environment(COMPONENT_ID, repo_root=repo_root)
    assert pair(result) == ("environment", ["unknown asset kind: nosuchkind"])