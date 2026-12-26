# hotdocs-criterion: sha256:a66ff4bb79ab4c5142a3bc594ebc226f1782f47aaee0c3ad1c42206729897337
import hashlib
import importlib.util
import sys
from pathlib import Path

import run_environment


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _write_component(repo_root, extra_lines):
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True, exist_ok=True)
    lines = [
        "---",
        "id: comp-foo",
        "title: Foo",
        "status: draft",
        "owners: [test-team]",
        "sealed: true",
        "source_path: legacy/foo/",
    ]
    lines.extend(extra_lines)
    lines.append("---")
    lines.append("")
    lines.append("# Foo")
    lines.append("")
    (comp_dir / "component.md").write_text("\n".join(lines))


def _close(env):
    close = getattr(env, "close", None)
    if callable(close):
        close()


def test_provision_raising_reports_adapter_failure(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    _write_component(repo_root, ["assets: [fake:data/table.txt]"])

    arch = repo_root / "specs" / "architecture"
    arch.mkdir(parents=True, exist_ok=True)
    (arch / "asset-kind-fake.md").write_text("# Fake kind\n\nAny text.\n")

    data_dir = repo_root / "gen" / "foo" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "table.txt").write_text("a=1\nb=2\n")

    kind_dir = repo_root / "gen" / "kind-fake"
    kind_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "from pathlib import Path\n"
        "\n"
        "KIND = " + repr("fake") + "\n"
        "\n"
        "\n"
        "def layout_errors(asset_file):\n"
        "    return []\n"
        "\n"
        "\n"
        "def surface(asset_file):\n"
        "    return {" + repr("names") + ": []}\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {" + repr("generator") + ": " + repr("Fake generator text.")
        + ", " + repr("test_author") + ": " + repr("Fake test author text.") + "}\n"
        "\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    def run(entry, args):\n"
        "        for line in Path(asset_file).read_text().splitlines():\n"
        "            if line.startswith(entry + " + repr("=") + "):\n"
        "                return int(line[len(entry) + 1:])\n"
        "        raise KeyError(entry)\n"
        "    return run\n"
        "\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return []\n"
        "\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    return None\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    raise RuntimeError(" + repr("boom") + ")\n"
    )
    (kind_dir / "kind_fake.py").write_text(source)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is False
        assert field(env, "failure_message") == "fake adapter failed: RuntimeError: boom"
    finally:
        _close(env)


def test_missing_component_md_declares_nothing(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    assert not (repo_root / "specs" / "components" / "foo" / "component.md").exists()

    adapter_path = Path(run_environment.__file__).parents[1] / "kind-python" / "kind_python.py"
    kind_python = load_module(adapter_path, "kind_python")
    expected = kind_python.provision(repo_root)
    expected_adapter_sha = "sha256:" + hashlib.sha256(adapter_path.read_bytes()).hexdigest()

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        assets = list(field(env, "assets"))
        assert len(assets) == 1
        entry = assets[0]
        assert field(entry, "kind") == "python"
        assert field(entry, "path") == "."
        assert field(entry, "definition_sha256") is None
        assert field(entry, "adapter_sha256") == expected_adapter_sha
        assert field(entry, "versions") == field(expected, "versions")
        assert field(entry, "lockfile_sha256") == field(expected, "lockfile_sha256")
        assert list(field(env, "drivers")) == []
    finally:
        _close(env)