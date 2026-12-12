# hotdocs-criterion: sha256:ed77916080158f17223bed0aa456b717b4e1fe3efe95d0e43bec865fccaee286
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


def write_component(repo_root, assets_line=None):
    lines = [
        "---",
        "id: comp-foo",
        "title: Foo",
        "status: draft",
        "owners: [team-foo]",
        "sealed: true",
        "source_path: legacy/foo/",
    ]
    if assets_line is not None:
        lines.append(assets_line)
    lines.append("---")
    lines.append("")
    lines.append("# Foo")
    lines.append("")
    write(repo_root / "specs" / "components" / "foo" / "component.md", "\n".join(lines))


def plant_fake_kind(repo_root, ok):
    if ok:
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
    write(
        repo_root / "specs" / "architecture" / "asset-kind-fake.md",
        "# Asset kind: fake\n\nA fake kind for tests.\n",
    )
    source = "\n".join([
        "from pathlib import Path",
        "",
        "KIND = " + repr("fake"),
        "",
        "",
        "def asset_runner(asset_file):",
        "    def run(entry, args):",
        "        for line in Path(asset_file).read_text().splitlines():",
        "            if line.startswith(entry + " + repr("=") + "):",
        "                return int(line.split(" + repr("=") + ", 1)[1])",
        "        raise KeyError(entry)",
        "    return run",
        "",
        "",
        "def provision(repo_root):",
        "    return " + repr(report),
        "",
    ])
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", source)
    write(repo_root / "gen" / "foo" / "data" / "table.txt", "a=1\nb=2\n")


def real_python_interpreter(repo_root):
    path = Path(run_environment.__file__).parents[1] / "kind-python" / "kind_python.py"
    module = load_module(path, "kind_python_expected_ac_runenv_001")
    report = module.provision(repo_root)
    return report["interpreter"]


def test_fake_kind_declared_prepares_ok_with_python_interpreter(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, "assets: [fake:data/table.txt]")
    plant_fake_kind(repo_root, ok=True)

    expected_interpreter = real_python_interpreter(repo_root)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True
        assert field(env, "failure_message") is None
        assert field(env, "interpreter") == expected_interpreter
    finally:
        env.close()


def test_unprovisioned_fake_kind_fails_with_its_reason(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, "assets: [fake:data/table.txt]")
    plant_fake_kind(repo_root, ok=False)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is False
        assert field(env, "failure_message") == "fake needs fakeprog >= 2"
    finally:
        env.close()


def test_kind_with_no_adapter_fails_as_unknown_asset_kind(tmp_path):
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