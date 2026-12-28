# hotdocs-criterion: sha256:1b9db3ba5734b1d8a98ffde5c2bd5f417d01499f698e4ecbb1a8c8d803d516aa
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


def fake_kind_source(provision_result):
    return (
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
        "    return " + repr(provision_result) + "\n"
    )


def plant_fake_kind(repo_root, ok):
    arch = repo_root / "specs" / "architecture"
    arch.mkdir(parents=True, exist_ok=True)
    (arch / "asset-kind-fake.md").write_text("# Asset kind: fake\n\nA fake kind for tests.\n")
    if ok:
        result = {"ok": True, "reason": "", "versions": {"fake": "1.0"}, "lockfile_sha256": None}
    else:
        result = {
            "ok": False,
            "reason": "fake needs fakeprog >= 2",
            "versions": {},
            "lockfile_sha256": None,
        }
    adapter_dir = repo_root / "gen" / "kind-fake"
    adapter_dir.mkdir(parents=True, exist_ok=True)
    (adapter_dir / "kind_fake.py").write_text(fake_kind_source(result))
    data_dir = repo_root / "gen" / "foo" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "table.txt").write_text("a=1\nb=2\n")
    write_component(repo_root, "assets: [fake:data/table.txt]")


def real_python_interpreter(repo_root):
    path = Path(run_environment.__file__).parents[1] / "kind-python" / "kind_python.py"
    kind_python = load_module(path, "kind_python")
    return kind_python.provision(repo_root)["interpreter"]


def test_fake_kind_prepares_with_python_interpreter(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_fake_kind(repo_root, ok=True)

    expected_interpreter = real_python_interpreter(repo_root)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True
        assert field(env, "failure_message") is None
        assert field(env, "interpreter") == expected_interpreter
    finally:
        env.close()


def test_unprovisioned_fake_kind_fails_with_reason(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_fake_kind(repo_root, ok=False)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is False
        assert field(env, "failure_message") == "fake needs fakeprog >= 2"
    finally:
        env.close()


def test_unknown_kind_fails_with_unknown_asset_kind(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, "assets: [nokind:x.txt]")

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is False
        assert field(env, "failure_message") == "unknown asset kind: nokind"
    finally:
        env.close()