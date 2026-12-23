# hotdocs-criterion: sha256:f1e12f095870208b4ee76bf74cca471978705603e4c250d648ced9584446ac83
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
    adapter = python_adapter_path()
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        kind_python = load_module(adapter, "kind_python")
    finally:
        sys.dont_write_bytecode = previous
    provisioned = kind_python.provision(repo_root)
    definition = repo_root / "specs" / "architecture" / "asset-kind-python.md"
    return {
        "kind": "python",
        "path": ".",
        "definition_sha256": sha256_of(definition) if definition.is_file() else None,
        "adapter_sha256": sha256_of(adapter),
        "versions": provisioned["versions"],
        "lockfile_sha256": provisioned["lockfile_sha256"],
    }


def plant_fake_driver(repo_root):
    log_path = str(repo_root / "closed.log")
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
    assert log_path  # path the fake writes is under repo_root
    driver_dir = repo_root / "gen" / "driver-fake"
    driver_dir.mkdir(parents=True, exist_ok=True)
    (driver_dir / "driver_fake.py").write_text(source)


def plant_product(repo_root):
    product_dir = repo_root / "specs" / "product"
    product_dir.mkdir(parents=True, exist_ok=True)
    (product_dir / "x.md").write_text(
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "drivers: [fake]\n"
        "---\n"
        "\n"
        "# X\n"
    )


def build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_fake_driver(repo_root)
    plant_product(repo_root)
    return repo_root


def as_plain(entry, names):
    return {name: field(entry, name) for name in names}


ASSET_FIELDS = ["kind", "path", "definition_sha256", "adapter_sha256", "versions", "lockfile_sha256"]


def test_capability_declaring_fake_driver(tmp_path):
    repo_root = build_repo(tmp_path)
    env = run_environment.prepare_capability("P-X", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")

        assets = list(field(env, "assets"))
        assert len(assets) == 1
        assert as_plain(assets[0], ASSET_FIELDS) == expected_python_entry(repo_root)

        drivers = list(field(env, "drivers"))
        assert len(drivers) == 1
        assert field(drivers[0], "name") == "fake"
        assert dict(field(drivers[0], "versions")) == {"fakedrv": "2.0"}
    finally:
        env.close()


def test_capability_without_product_file_declares_no_drivers(tmp_path):
    repo_root = build_repo(tmp_path)
    env = run_environment.prepare_capability("P-Y", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        assert list(field(env, "drivers")) == []
    finally:
        env.close()