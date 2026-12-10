# hotdocs-criterion: sha256:df5123f590efea997524410683366a5ce4c723f92ccbc9a7c458594fa260fbe9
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


def python_adapter_path():
    return Path(run_environment.__file__).parents[1] / "kind-python" / "kind_python.py"


def expected_python_entry(repo_root):
    path = python_adapter_path()
    module = load_module(path, "kind_python_expected_ac_runenv_006")
    report = module.provision(repo_root)
    return {
        "versions": field(report, "versions"),
        "lockfile_sha256": field(report, "lockfile_sha256"),
        "adapter_sha256": sha256_of(path),
    }


def plant_fake_driver(repo_root):
    driver_dir = repo_root / "gen" / "driver-fake"
    driver_dir.mkdir(parents=True, exist_ok=True)
    closed_log = repo_root / "closed.log"
    source = (
        "from pathlib import Path\n"
        "\n"
        "NAME = " + repr("fake") + "\n"
        "FIXTURE = " + repr("fake_session") + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {" + repr("test_author") + ": " + repr("Fake driver text.") + "}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {" + repr("ok") + ": True, " + repr("reason") + ": " + repr("")
        + ", " + repr("versions") + ": {" + repr("fakedrv") + ": " + repr("2.0") + "}, "
        + repr("lockfile_sha256") + ": None}\n"
        "\n"
        "\n"
        "class _Session:\n"
        "    def __init__(self, repo_root):\n"
        "        self.value = " + repr("open") + "\n"
        "        self._log = Path(repo_root) / " + repr("closed.log") + "\n"
        "\n"
        "    def close(self):\n"
        "        with open(self._log, " + repr("a") + ") as handle:\n"
        "            handle.write(" + repr("closed\n") + ")\n"
        "\n"
        "\n"
        "def open_session(repo_root, work_dir):\n"
        "    return _Session(repo_root)\n"
    )
    (driver_dir / "driver_fake.py").write_text(source)
    return closed_log


def write_product(repo_root, name, product_id, drivers_line):
    product_dir = repo_root / "specs" / "product"
    product_dir.mkdir(parents=True, exist_ok=True)
    lines = [
        "---",
        "id: " + product_id,
        "title: Product " + product_id,
        "status: draft",
        "owners: [pipeline-team]",
    ]
    if drivers_line is not None:
        lines.append(drivers_line)
    lines += ["---", "", "# Product " + product_id, ""]
    (product_dir / name).write_text("\n".join(lines))


def check_python_only_assets(env, repo_root):
    assets = list(field(env, "assets"))
    assert len(assets) == 1
    entry = assets[0]
    expected = expected_python_entry(repo_root)
    assert field(entry, "kind") == "python"
    assert field(entry, "path") == "."
    assert field(entry, "definition_sha256") is None
    assert field(entry, "adapter_sha256") == expected["adapter_sha256"]
    assert field(entry, "versions") == expected["versions"]
    assert field(entry, "lockfile_sha256") == expected["lockfile_sha256"]


def test_capability_declaring_fake_driver(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_fake_driver(repo_root)
    write_product(repo_root, "x.md", "P-X", "drivers: [fake]")

    env = run_environment.prepare_capability("P-X", repo_root)
    try:
        assert field(env, "ok") is True
        check_python_only_assets(env, repo_root)
        drivers = list(field(env, "drivers"))
        assert len(drivers) == 1
        assert field(drivers[0], "name") == "fake"
        assert field(drivers[0], "versions") == {"fakedrv": "2.0"}
    finally:
        env.close()


def test_capability_with_no_product_file_has_no_drivers(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_fake_driver(repo_root)
    write_product(repo_root, "x.md", "P-X", "drivers: [fake]")

    env = run_environment.prepare_capability("P-Y", repo_root)
    try:
        assert field(env, "ok") is True
        assert list(field(env, "drivers")) == []
        check_python_only_assets(env, repo_root)
    finally:
        env.close()