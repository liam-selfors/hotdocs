# hotdocs-criterion: sha256:5d65fa8e267fdd64deb2b2c7b9d198072e19e83b8667f9fdd10e6cecef940f54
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
        + "id: comp-foo\n"
        + "title: Foo\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "sealed: true\n"
        + "source_path: legacy/foo/\n"
        + "".join(line + "\n" for line in extra_lines)
        + "---\n"
        + "\n"
        + "# Foo\n"
    )
    (comp_dir / "component.md").write_text(text)


def plant_raising_fake_kind(repo_root):
    arch = repo_root / "specs" / "architecture"
    arch.mkdir(parents=True, exist_ok=True)
    (arch / "asset-kind-fake.md").write_text("# Asset kind: fake\n\nA fake kind.\n")

    adapter_dir = repo_root / "gen" / "kind-fake"
    adapter_dir.mkdir(parents=True, exist_ok=True)
    source = (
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
    (adapter_dir / "kind_fake.py").write_text(source)

    data_dir = repo_root / "gen" / "foo" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "table.txt").write_text("a=1\nb=2\n")


def test_fake_kind_provision_raising_is_reported_not_raised(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, ["assets: [fake:data/table.txt]"])
    plant_raising_fake_kind(repo_root)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is False
        assert field(env, "failure_message") == "fake adapter failed: RuntimeError: boom"
    finally:
        env.close()


def test_missing_component_md_declares_nothing(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    assert not (repo_root / "specs" / "components" / "foo" / "component.md").exists()

    python_adapter = Path(run_environment.__file__).parents[1] / "kind-python" / "kind_python.py"
    kind_python = load_module(python_adapter, "kind_python")
    expected = kind_python.provision(repo_root)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True
        assert field(env, "failure_message") is None

        assets = list(field(env, "assets"))
        assert len(assets) == 1
        entry = assets[0]
        assert field(entry, "kind") == "python"
        assert field(entry, "path") == "."
        assert field(entry, "definition_sha256") is None
        assert field(entry, "adapter_sha256") == sha256_of(python_adapter)
        assert field(entry, "versions") == field(expected, "versions")
        assert field(entry, "lockfile_sha256") == field(expected, "lockfile_sha256")

        assert list(field(env, "drivers")) == []
    finally:
        env.close()