# hotdocs-criterion: sha256:fecbce344627ba1504d57fe1370360ed9a82245e662230ca418aa1321b09fabf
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


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def write_component(repo_root, assets_line):
    lines = [
        "---",
        "id: comp-foo",
        "title: Foo",
        "status: draft",
        "owners: [pipeline-team]",
        "depends_on: []",
        "sealed: true",
        "source_path: legacy/foo/",
    ]
    if assets_line is not None:
        lines.append(assets_line)
    lines += ["---", "", "# Foo", ""]
    write(repo_root / "specs" / "components" / "foo" / "component.md", "\n".join(lines))


def write_fake_kind(repo_root, provisioned):
    write(
        repo_root / "specs" / "architecture" / "asset-kind-fake.md",
        "# Asset kind fake\n\nA fake kind for tests.\n",
    )
    if provisioned:
        report = {"ok": True, "reason": "", "versions": {"fake": "1.0"}, "lockfile_sha256": None}
    else:
        report = {
            "ok": False,
            "reason": "fake needs fakeprog >= 2",
            "versions": {},
            "lockfile_sha256": None,
        }
    source = (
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
        "    return " + repr(report) + "\n"
    )
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", source)
    write(repo_root / "gen" / "foo" / "data" / "table.txt", "a=1\nb=2\n")


def real_python_interpreter(repo_root):
    adapter = Path(run_environment.__file__).parents[1] / "kind-python" / "kind_python.py"
    module = load_module(adapter, "kind_python")
    report = module.provision(repo_root)
    return field(report, "interpreter")


def test_fake_kind_declared_prepares_ok(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, "assets: [fake:data/table.txt]")
    write_fake_kind(repo_root, provisioned=True)

    expected = real_python_interpreter(repo_root)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True
        assert field(env, "failure_message") is None
        assert field(env, "interpreter") == expected
    finally:
        env.close()


def test_unprovisioned_fake_kind_fails_with_its_reason(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, "assets: [fake:data/table.txt]")
    write_fake_kind(repo_root, provisioned=False)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is False
        assert field(env, "failure_message") == "fake needs fakeprog >= 2"
    finally:
        env.close()


def test_kind_without_adapter_fails_as_unknown(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, "assets: [nokind:x.txt]")
    write(repo_root / "gen" / "foo" / "x.txt", "x\n")

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is False
        assert field(env, "failure_message") == "unknown asset kind: nokind"
    finally:
        env.close()