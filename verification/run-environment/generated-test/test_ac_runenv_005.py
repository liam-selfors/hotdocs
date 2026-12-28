# hotdocs-criterion: sha256:7cb72b5ed988f4905b0d90e007e4a04d910cb5a655fc25f20ff3e5bfaa8a09fc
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


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def component_md(extra_lines):
    lines = [
        "---",
        "id: comp-foo",
        "title: Foo",
        "status: draft",
        "owners: [pipeline-team]",
        "sealed: true",
        "source_path: legacy/foo/",
    ]
    lines.extend(extra_lines)
    lines.append("---")
    lines.append("")
    lines.append("# Foo")
    lines.append("")
    return "\n".join(lines)


def close_env(env):
    try:
        plugin_dir = field(env, "plugin_dir")
    except Exception:
        plugin_dir = None
    if plugin_dir is not None:
        env.close()


def test_provision_raising_is_reported_not_raised(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        component_md(["assets: [fake:data/table.txt]"]),
    )
    write(repo_root / "gen" / "foo" / "data" / "table.txt", "a=1\nb=2\n")
    write(
        repo_root / "specs" / "architecture" / "asset-kind-fake.md",
        "# Asset kind: fake\n\nA fake kind for tests.\n",
    )
    adapter_src = (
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
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", adapter_src)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is False
        assert field(env, "failure_message") == "fake adapter failed: RuntimeError: boom"
    finally:
        close_env(env)


def test_missing_component_md_declares_nothing(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    assert not (repo_root / "specs" / "components" / "foo" / "component.md").exists()

    adapter_path = Path(run_environment.__file__).parents[1] / "kind-python" / "kind_python.py"
    kind_python = load_module(adapter_path, "kind_python")
    provisioned = kind_python.provision(repo_root)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        assets = list(field(env, "assets"))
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
        close_env(env)