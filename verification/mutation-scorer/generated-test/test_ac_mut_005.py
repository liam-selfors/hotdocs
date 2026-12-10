# hotdocs-criterion: sha256:b7ee8153884d06d14e09d2a2d2aa145c2fe8bdb1a3b826a7f811fe4ccf94f745
import importlib.util
import sys
from pathlib import Path

import mutation_scorer


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _fake_kind_source():
    lines = [
        "from pathlib import Path",
        "",
        "KIND = " + repr("fake"),
        "",
        "",
        "def layout_errors(asset_file):",
        "    return []",
        "",
        "",
        "def surface(asset_file):",
        "    return dict(names=[])",
        "",
        "",
        "def provision(repo_root):",
        "    return dict(ok=True, reason=" + repr("") + ", versions=dict(fake="
        + repr("1.0") + "), lockfile_sha256=None, interpreter=None)",
        "",
        "",
        "def guidance():",
        "    return dict(generator=" + repr("") + ", test_author=" + repr("") + ")",
        "",
        "",
        "def asset_runner(asset_file):",
        "    def run(entry, args):",
        "        for line in Path(asset_file).read_text().splitlines():",
        "            if line.startswith(entry + " + repr("=") + "):",
        "                return int(line[len(entry) + 1:])",
        "        return None",
        "    return run",
        "",
        "",
        "def strength_sites(asset_file):",
        "    raise ValueError(" + repr("bad site") + ")",
        "",
        "",
        "def apply_site(asset_file, site):",
        "    path = Path(asset_file)",
        "    lines = path.read_text().splitlines()",
        "    index = int(site[" + repr("description") + "].split(" + repr(":") + ")[0]) - 1",
        "    key, value = lines[index].split(" + repr("=") + ", 1)",
        "    lines[index] = key + " + repr("=") + " + str(int(value) + 1)",
        "    path.write_text(" + repr("\n") + ".join(lines) + " + repr("\n") + ")",
        "",
    ]
    return "\n".join(lines)


def test_ac_mut_005_adapter_strength_sites_raising_is_reported(tmp_path):
    repo_root = tmp_path / "repo"
    tests_dir = tmp_path / "tests"
    repo_root.mkdir()
    tests_dir.mkdir()

    _write(
        repo_root / "specs" / "components" / "qux" / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "sealed: true\n"
        "source_path: legacy/qux/\n"
        "assets: [fake:data/table.txt]\n"
        "---\n"
        "\n"
        "# Qux\n",
    )
    _write(
        repo_root / "gen" / "qux" / "qux.py",
        "def add(a, b):\n"
        "    return a + b\n",
    )
    _write(repo_root / "gen" / "qux" / "data" / "table.txt", "a=1\nb=2\n")

    _write(
        repo_root / "specs" / "architecture" / "asset-kind-fake.md",
        "# Fake kind\n\nA fake asset kind for tests.\n",
    )
    _write(repo_root / "gen" / "kind-fake" / "kind_fake.py", _fake_kind_source())

    test_file = tests_dir / "test_qux_passes.py"
    _write(
        test_file,
        "import qux\n"
        "\n"
        "\n"
        "def test_add():\n"
        "    assert qux.add(1, 2) == 3\n",
    )

    run_env_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    run_environment = load_module(run_env_path, "run_environment")

    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")

        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )

        assert field(result, "mutation_score") is None
        assert (
            field(result, "mutation_error")
            == "fake adapter failed: ValueError: bad site"
        )
    finally:
        environment.close()