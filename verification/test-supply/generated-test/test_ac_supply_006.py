# hotdocs-criterion: sha256:d7a15db8a2dd7c7f4dcc7d8ef658cc0bad72ffa23010f81acff3192eba8c39b0
import hashlib
import json
from pathlib import Path

import test_supply


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BUNDLE_TEXTS = {
    "criterion_text": "c",
    "requirement_text": "r",
    "interface": "i",
    "glossary": "g",
    "testing": "",
}


def correct_header():
    payload = json.dumps(
        {k: BUNDLE_TEXTS[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def plant_assembler(repo_root):
    d = repo_root / "gen" / "spec-bundle-assembler"
    d.mkdir(parents=True, exist_ok=True)
    src = (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-001',\n"
        "        'criterion_text': " + repr(BUNDLE_TEXTS["criterion_text"]) + ",\n"
        "        'requirement_text': " + repr(BUNDLE_TEXTS["requirement_text"]) + ",\n"
        "        'interface': " + repr(BUNDLE_TEXTS["interface"]) + ",\n"
        "        'glossary': " + repr(BUNDLE_TEXTS["glossary"]) + ",\n"
        "        'testing': " + repr(BUNDLE_TEXTS["testing"]) + ",\n"
        "        'dependency_interfaces': {},\n"
        "        'fixtures': {},\n"
        "    }\n"
    )
    (d / "spec_bundle_assembler.py").write_text(src, encoding="utf-8")


def plant_probe_package(repo_root):
    d = repo_root / "gen" / "test-probe" / "test_probe"
    d.mkdir(parents=True, exist_ok=True)
    log_path = str(repo_root / "probe.log")
    src = (
        "import json\n"
        "\n"
        "GATE_VERSION = 'test-probe@1.7.0'\n"
        "\n"
        "\n"
        "class ProbeReport:\n"
        "    def __init__(self, ok, findings, tests_run, tests_reached):\n"
        "        self.ok = ok\n"
        "        self.findings = findings\n"
        "        self.tests_run = tests_run\n"
        "        self.tests_reached = tests_reached\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {\n"
        "            'ok': self.ok,\n"
        "            'findings': [dict(f) for f in self.findings],\n"
        "            'tests_run': self.tests_run,\n"
        "            'tests_reached': self.tests_reached,\n"
        "        }\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(" + repr(log_path) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'module_name': module_name, 'kwargs': kwargs}, default=str) + '\\n')\n"
        "    return ProbeReport(True, [], 1, 1)\n"
    )
    (d / "__init__.py").write_text(src, encoding="utf-8")


def plant_committed_test(repo_root):
    d = repo_root / "verification" / "foo" / "generated-test"
    d.mkdir(parents=True, exist_ok=True)
    path = d / "test_ac_foo_001.py"
    path.write_text(
        correct_header() + "\n"
        "import foo\n"
        "\n"
        "\n"
        "def test_foo():\n"
        "    assert foo.run() is not None\n",
        encoding="utf-8",
    )
    return path


def test_probe_planted_as_package_is_used_for_current_committed_test(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_assembler(repo_root)
    plant_probe_package(repo_root)
    committed = plant_committed_test(repo_root)

    result = test_supply.supply("comp-foo", "AC-FOO-001", repo_root)

    log = repo_root / "probe.log"
    assert log.is_file(), "the package probe stand-in was never called"
    lines = [ln for ln in log.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1, lines

    path = field(result, "path")
    assert path is not None
    assert Path(path).resolve() == committed.resolve()
    assert field(result, "failure_origin") is None