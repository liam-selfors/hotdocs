# hotdocs-criterion: sha256:1434dc1410daa006ec6453d1d40ddf84bada6ac6113791de77972f595fcf65a4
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


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_component(repo_root, assets_line):
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True, exist_ok=True)
    text = (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        + assets_line + "\n"
        "---\n"
        "\n"
        "# Foo\n"
    )
    (comp_dir / "component.md").write_text(text)


FAKE_ADAPTER_SOURCE = (
    "from pathlib import Path\n"
    "\n"
    "KIND = " + repr("fake") + "\n"
    "\n"
    "\n"
    "class AssetError(Exception):\n"
    "    pass\n"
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
    "def provision(repo_root):\n"
    "    return {" + repr("ok") + ": True, " + repr("reason") + ": " + repr("") + ", "
    + repr("versions") + ": {" + repr("fake") + ": " + repr("1.0") + "}, "
    + repr("lockfile_sha256") + ": None, " + repr("interpreter") + ": None}\n"
    "\n"
    "\n"
    "def guidance():\n"
    "    return {" + repr("generator") + ": " + repr("Fake generator text.") + ", "
    + repr("test_author") + ": " + repr("Fake test author text.") + "}\n"
    "\n"
    "\n"
    "def asset_runner(asset_file):\n"
    "    def run(entry, args):\n"
    "        for line in Path(asset_file).read_text().splitlines():\n"
    "            if line.startswith(entry + " + repr("=") + "):\n"
    "                return int(line[len(entry) + 1:])\n"
    "        raise AssetError(" + repr("no such entry") + ")\n"
    "    return run\n"
    "\n"
    "\n"
    "def strength_sites(asset_file):\n"
    "    return []\n"
    "\n"
    "\n"
    "def apply_site(asset_file, site):\n"
    "    return None\n"
)


def plant_fake_kind(repo_root):
    definition = repo_root / "specs" / "architecture" / "asset-kind-fake.md"
    definition.parent.mkdir(parents=True, exist_ok=True)
    definition.write_text("# Asset kind: fake\n\nAny text.\n")
    adapter = repo_root / "gen" / "kind-fake" / "kind_fake.py"
    adapter.parent.mkdir(parents=True, exist_ok=True)
    adapter.write_text(FAKE_ADAPTER_SOURCE)
    data = repo_root / "gen" / "foo" / "data" / "table.txt"
    data.parent.mkdir(parents=True, exist_ok=True)
    data.write_text("a=1\nb=2\n")
    return definition, adapter


def real_python_versions(repo_root):
    path = Path(run_environment.__file__).parents[1] / "kind-python" / "kind_python.py"
    module = load_module(path, "kind_python")
    return module.provision(repo_root)["versions"]


def is_sha256(value):
    if not isinstance(value, str) or not value.startswith("sha256:"):
        return False
    hexpart = value[len("sha256:"):]
    return len(hexpart) == 64 and all(c in "0123456789abcdef" for c in hexpart)


def test_fake_kind_assets_entries(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, "assets: [fake:data/table.txt]")
    definition, adapter = plant_fake_kind(repo_root)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assets = field(env, "assets")
        assert len(assets) == 2

        first = assets[0]
        assert field(first, "kind") == "python"
        assert field(first, "path") == "."
        assert field(first, "versions") == real_python_versions(repo_root)

        second = assets[1]
        assert field(second, "kind") == "fake"
        assert field(second, "path") == "data/table.txt"
        expected_def = sha(definition)
        expected_adapter = sha(adapter)
        assert is_sha256(expected_def) and is_sha256(expected_adapter)
        assert field(second, "definition_sha256") == expected_def
        assert field(second, "adapter_sha256") == expected_adapter
        assert field(second, "versions") == {"fake": "1.0"}
        assert field(second, "lockfile_sha256") is None
    finally:
        env.close()


def test_kind_without_adapter_or_definition(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, "assets: [nokind:x.txt]")

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assets = field(env, "assets")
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