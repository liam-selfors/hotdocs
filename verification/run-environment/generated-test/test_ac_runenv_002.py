# hotdocs-criterion: sha256:9f506838e63236992008d8fe3bd10651bbb12b00f96daca5ad42d6047d973f8e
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


def python_adapter_path():
    return Path(run_environment.__file__).parents[1] / "kind-python" / "kind_python.py"


def write_component(repo_root, assets_line):
    comp = repo_root / "specs" / "components" / "foo"
    comp.mkdir(parents=True, exist_ok=True)
    text = (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        + assets_line + "\n"
        "---\n"
        "\n"
        "# Foo\n"
    )
    (comp / "component.md").write_text(text)


FAKE_ADAPTER = (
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
    "    return {" + repr("ok") + ": True, " + repr("reason") + ": " + repr("")
    + ", " + repr("versions") + ": {" + repr("fake") + ": " + repr("1.0") + "}, "
    + repr("lockfile_sha256") + ": None}\n"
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
    "        raise AssetError(" + repr("no entry") + ")\n"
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


def test_assets_python_first_then_fake_kind(tmp_path):
    repo_root = tmp_path
    write_component(repo_root, "assets: [fake:data/table.txt]")
    definition = repo_root / "specs" / "architecture" / "asset-kind-fake.md"
    definition.parent.mkdir(parents=True, exist_ok=True)
    definition.write_text("# Asset kind: fake\n\nAny text.\n")
    adapter = repo_root / "gen" / "kind-fake" / "kind_fake.py"
    adapter.parent.mkdir(parents=True, exist_ok=True)
    adapter.write_text(FAKE_ADAPTER)
    data = repo_root / "gen" / "foo" / "data" / "table.txt"
    data.parent.mkdir(parents=True, exist_ok=True)
    data.write_text("a=1\nb=2\n")

    py_path = python_adapter_path()
    kind_python = load_module(py_path, "kind_python")
    expected_python = kind_python.provision(repo_root)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assets = list(field(env, "assets"))
        assert len(assets) == 2

        first = assets[0]
        assert field(first, "kind") == "python"
        assert field(first, "path") == "."
        assert field(first, "versions") == field(expected_python, "versions")
        assert field(first, "adapter_sha256") == sha(py_path)
        assert field(first, "definition_sha256") is None

        second = assets[1]
        assert field(second, "kind") == "fake"
        assert field(second, "path") == "data/table.txt"
        assert field(second, "definition_sha256") == sha(definition)
        assert field(second, "adapter_sha256") == sha(adapter)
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


def test_assets_kind_with_no_adapter_and_no_definition(tmp_path):
    repo_root = tmp_path
    write_component(repo_root, "assets: [nokind:x.txt]")

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assets = list(field(env, "assets"))
        assert len(assets) == 2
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