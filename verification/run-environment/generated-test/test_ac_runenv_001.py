# hotdocs-criterion: sha256:08b3e2585f6ac4158547af0ff5622984d0a39e3cb01c949709d32402a0e204d7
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


def close_env(env):
    closer = getattr(env, "close", None)
    if callable(closer):
        closer()


def write_component(repo_root, assets_line):
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True, exist_ok=True)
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
    (comp_dir / "component.md").write_text("\n".join(lines))


def write_fake_kind(repo_root, provisioned):
    arch = repo_root / "specs" / "architecture"
    arch.mkdir(parents=True, exist_ok=True)
    (arch / "asset-kind-fake.md").write_text("# Asset kind: fake\n\nA fake kind for tests.\n")

    if provisioned:
        report = {
            "ok": True,
            "reason": "",
            "versions": {"fake": "1.0"},
            "lockfile_sha256": None,
            "interpreter": None,
        }
    else:
        report = {
            "ok": False,
            "reason": "fake needs fakeprog >= 2",
            "versions": {},
            "lockfile_sha256": None,
            "interpreter": None,
        }

    source = (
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
        "    return " + repr({"names": []}) + "\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(report) + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "Fake generator text.", "test_author": "Fake test author text."}) + "\n"
        "\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    asset_file = Path(asset_file)\n"
        "\n"
        "    def run(entry, args):\n"
        "        for line in asset_file.read_text().splitlines():\n"
        "            if line.startswith(entry + " + repr("=") + "):\n"
        "                return int(line[len(entry) + 1:])\n"
        "        raise AssetError(" + repr("no such entry") + ")\n"
        "\n"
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
    kind_dir = repo_root / "gen" / "kind-fake"
    kind_dir.mkdir(parents=True, exist_ok=True)
    (kind_dir / "kind_fake.py").write_text(source)

    data_dir = repo_root / "gen" / "foo" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "table.txt").write_text("a=1\nb=2\n")


def real_python_interpreter(repo_root):
    adapter_path = Path(run_environment.__file__).parents[1] / "kind-python" / "kind_python.py"
    kind_python = load_module(adapter_path, "kind_python")
    report = kind_python.provision(repo_root)
    return report["interpreter"]


def test_fake_kind_provisioned_uses_python_interpreter(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, "assets: [fake:data/table.txt]")
    write_fake_kind(repo_root, provisioned=True)

    expected_interpreter = real_python_interpreter(repo_root)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True
        assert field(env, "failure_message") is None
        assert field(env, "interpreter") == expected_interpreter
    finally:
        close_env(env)


def test_unprovisioned_fake_kind_fails_with_reason(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, "assets: [fake:data/table.txt]")
    write_fake_kind(repo_root, provisioned=False)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is False
        assert field(env, "failure_message") == "fake needs fakeprog >= 2"
    finally:
        close_env(env)


def test_unknown_asset_kind_fails(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, "assets: [nokind:x.txt]")
    (repo_root / "gen" / "foo").mkdir(parents=True, exist_ok=True)
    (repo_root / "gen" / "foo" / "x.txt").write_text("x\n")

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is False
        assert field(env, "failure_message") == "unknown asset kind: nokind"
    finally:
        close_env(env)