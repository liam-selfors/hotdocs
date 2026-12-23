# hotdocs-criterion: sha256:58824df2514e080e81bffdaadbd4b0f4c41cfc598d6cd734116590410fdbd47c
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


def file_hash(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def real_python_adapter_path():
    return Path(run_environment.__file__).parents[1] / "kind-python" / "kind_python.py"


def write_component(repo_root, assets_line):
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True, exist_ok=True)
    text = (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        + assets_line + "\n"
        "---\n"
        "\n"
        "# Foo\n"
    )
    (comp_dir / "component.md").write_text(text)


FAKE_KIND_SOURCE = (
    "from pathlib import Path\n"
    "\n"
    "KIND = " + repr("fake") + "\n"
    "\n"
    "\n"
    "def asset_runner(asset_file):\n"
    "    asset_file = Path(asset_file)\n"
    "\n"
    "    def run(entry, args):\n"
    "        prefix = entry + " + repr("=") + "\n"
    "        for line in asset_file.read_text().splitlines():\n"
    "            if line.startswith(prefix):\n"
    "                return int(line[len(prefix):])\n"
    "        raise KeyError(entry)\n"
    "\n"
    "    return run\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return " + repr({"ok": True, "reason": "", "versions": {"fake": "1.0"}, "lockfile_sha256": None}) + "\n"
)


def plant_fake_kind(repo_root):
    arch = repo_root / "specs" / "architecture"
    arch.mkdir(parents=True, exist_ok=True)
    definition = arch / "asset-kind-fake.md"
    definition.write_text("# Asset kind: fake\n\nA fake kind for tests.\n")
    adapter_dir = repo_root / "gen" / "kind-fake"
    adapter_dir.mkdir(parents=True, exist_ok=True)
    adapter = adapter_dir / "kind_fake.py"
    adapter.write_text(FAKE_KIND_SOURCE)
    data_dir = repo_root / "gen" / "foo" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "table.txt").write_text("a=1\nb=2\n")
    return definition, adapter


def expected_python_versions(repo_root):
    kind_python = load_module(real_python_adapter_path(), "kind_python")
    report = kind_python.provision(repo_root)
    return report["versions"] if isinstance(report, dict) else getattr(report, "versions")


def test_fake_kind_assets_entries(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, "assets: [fake:data/table.txt]")
    definition, adapter = plant_fake_kind(repo_root)

    python_versions = expected_python_versions(repo_root)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assets = list(field(env, "assets"))
        assert len(assets) == 2

        first = assets[0]
        assert field(first, "kind") == "python"
        assert field(first, "path") == "."
        assert field(first, "versions") == python_versions
        assert field(first, "adapter_sha256") == file_hash(real_python_adapter_path())

        second = assets[1]
        assert field(second, "kind") == "fake"
        assert field(second, "path") == "data/table.txt"
        assert field(second, "definition_sha256") == file_hash(definition)
        assert field(second, "adapter_sha256") == file_hash(adapter)
        assert field(second, "versions") == {"fake": "1.0"}
        assert field(second, "lockfile_sha256") is None

        for h in (field(second, "definition_sha256"), field(second, "adapter_sha256")):
            assert h.startswith("sha256:")
            hexpart = h[len("sha256:"):]
            assert len(hexpart) == 64
            assert hexpart == hexpart.lower()
            int(hexpart, 16)
    finally:
        env.close()


def test_unknown_kind_assets_entry(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, "assets: [nokind:x.txt]")

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assets = list(field(env, "assets"))
        assert len(assets) >= 2
        assert field(assets[0], "kind") == "python"
        assert field(assets[0], "path") == "."

        second = assets[1]
        assert field(second, "kind") == "nokind"
        assert field(second, "path") == "x.txt"
        assert field(second, "adapter_sha256") is None
        assert field(second, "definition_sha256") is None
        assert field(second, "versions") == {}
        assert field(second, "lockfile_sha256") is None
    finally:
        env.close()