# hotdocs-criterion: sha256:092c84baf88f1f8a40b13e30fd73041f7eac5e0ae165c2edeedc544672ed5335
import importlib.util
import sys
from pathlib import Path

import run_environment


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def write_component(repo_root, assets_line):
    text = (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
    )
    if assets_line is not None:
        text += assets_line + "\n"
    text += "---\n\n# Foo\n"
    write(repo_root / "specs" / "components" / "foo" / "component.md", text)


FAKE_KIND_HEAD = (
    "from pathlib import Path\n"
    "\n"
    "KIND = \"fake\"\n"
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
    "    return {\"names\": []}\n"
    "\n"
    "\n"
    "def guidance():\n"
    "    return {\"generator\": \"Fake generator text.\", \"test_author\": \"Fake test author text.\"}\n"
    "\n"
    "\n"
    "def asset_runner(asset_file):\n"
    "    def run(entry, args):\n"
    "        for line in Path(asset_file).read_text().splitlines():\n"
    "            if line.startswith(entry + \"=\"):\n"
    "                return int(line[len(entry) + 1:])\n"
    "        raise AssetError(\"no entry: \" + entry)\n"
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
)


def plant_fake_kind(repo_root, ok, reason, versions):
    write(repo_root / "specs" / "architecture" / "asset-kind-fake.md", "# Fake kind\n\nAny text.\n")
    source = (
        FAKE_KIND_HEAD
        + "def provision(repo_root):\n"
        + "    return {\"ok\": " + repr(ok)
        + ", \"reason\": " + repr(reason)
        + ", \"versions\": " + repr(versions)
        + ", \"lockfile_sha256\": None, \"interpreter\": None}\n"
    )
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", source)
    write(repo_root / "gen" / "foo" / "data" / "table.txt", "a=1\nb=2\n")
    write_component(repo_root, "assets: [fake:data/table.txt]")


def real_python_interpreter(repo_root):
    path = Path(run_environment.__file__).parents[1] / "kind-python" / "kind_python.py"
    kind_python = load_module(path, "kind_python")
    report = kind_python.provision(repo_root)
    return report["interpreter"]


def close_env(env):
    try:
        env.close()
    except Exception:
        pass


def test_provisioned_fake_kind_uses_python_interpreter(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_fake_kind(repo_root, True, "", {"fake": "1.0"})

    expected = real_python_interpreter(repo_root)
    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True
        assert field(env, "failure_message") is None
        assert expected is not None
        assert str(field(env, "interpreter")) == str(expected)
    finally:
        close_env(env)


def test_unprovisioned_fake_kind_reports_its_reason(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_fake_kind(repo_root, False, "fake needs fakeprog >= 2", {})

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is False
        assert field(env, "failure_message") == "fake needs fakeprog >= 2"
    finally:
        close_env(env)


def test_kind_without_adapter_is_unknown(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, "assets: [nokind:x.txt]")
    write(repo_root / "gen" / "foo" / "x.txt", "x\n")

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is False
        assert field(env, "failure_message") == "unknown asset kind: nokind"
    finally:
        close_env(env)