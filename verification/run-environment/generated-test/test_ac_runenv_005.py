# hotdocs-criterion: sha256:ed9810e2aa77a9640389f289c0e24d2a6b5ecb60065d624124dd064029257892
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


def sha256_of(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_component(repo_root, extra_lines):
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
        + "".join(line + "\n" for line in extra_lines)
        + "---\n"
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
    "    def run(entry, args):\n"
    "        for line in Path(asset_file).read_text().splitlines():\n"
    "            if line.startswith(entry + " + repr("=") + "):\n"
    "                return int(line[len(entry) + 1:])\n"
    "        raise KeyError(entry)\n"
    "    return run\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    raise RuntimeError(" + repr("boom") + ")\n"
)


def test_provision_raising_ends_with_ok_false_and_message(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, ["assets: [fake:data/table.txt]"])

    arch = repo_root / "specs" / "architecture"
    arch.mkdir(parents=True, exist_ok=True)
    (arch / "asset-kind-fake.md").write_text("# Fake kind\n\nAny text.\n")

    kind_dir = repo_root / "gen" / "kind-fake"
    kind_dir.mkdir(parents=True, exist_ok=True)
    (kind_dir / "kind_fake.py").write_text(FAKE_KIND_SOURCE)

    data_dir = repo_root / "gen" / "foo" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "table.txt").write_text("a=1\nb=2\n")

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is False
        assert field(env, "failure_message") == "fake adapter failed: RuntimeError: boom"
    finally:
        env.close()


def test_missing_component_md_declares_nothing(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    adapter_path = Path(run_environment.__file__).parents[1] / "kind-python" / "kind_python.py"
    kind_python = load_module(adapter_path, "kind_python")
    provisioned = kind_python.provision(repo_root)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True
        assets = field(env, "assets")
        assert len(assets) == 1
        entry = assets[0]
        assert field(entry, "kind") == "python"
        assert field(entry, "path") == "."
        assert field(entry, "definition_sha256") is None
        assert field(entry, "adapter_sha256") == sha256_of(adapter_path)
        assert field(entry, "versions") == provisioned["versions"]
        assert field(entry, "lockfile_sha256") == provisioned["lockfile_sha256"]
        assert list(field(env, "drivers")) == []
    finally:
        env.close()