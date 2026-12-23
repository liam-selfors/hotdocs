# hotdocs-criterion: sha256:98730cb50cc7c4c0caa35b994fc96b6d53f946ea37b985158533dc10becf7a73
import hashlib
import json
from pathlib import Path

import test_supply


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


ASSEMBLER_SOURCE = (
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criterion_id': criterion_id,\n"
    "        'covers': 'R-FOO-001',\n"
    "        'criterion_text': 'c',\n"
    "        'requirement_text': 'r',\n"
    "        'interface': 'i',\n"
    "        'glossary': 'g',\n"
    "        'dependency_interfaces': {},\n"
    "        'testing': '',\n"
    "        'fixtures': {},\n"
    "    }\n"
)


def _probe_source(log_path):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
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
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'module_name': module_name, 'kwargs': kwargs}, default=str) + '\\n')\n"
        "    return ProbeReport(True, [], 1, 1)\n"
        "\n"
        "\n"
        "GATE_VERSION = 'test-probe@1.6.0'\n"
    )


def _header():
    bundle = {
        "criterion_text": "c",
        "requirement_text": "r",
        "interface": "i",
        "glossary": "g",
        "testing": "",
    }
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _make_author(log_path):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "m",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {"path": "x", "content": _header() + "\n\ndef test_authored():\n    assert True\n"},
        }

    return test_author


def test_ac_supply_006_probe_package_current_committed_test(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    assembler_dir = repo_root / "gen" / "spec-bundle-assembler"
    assembler_dir.mkdir(parents=True)
    (assembler_dir / "spec_bundle_assembler.py").write_text(ASSEMBLER_SOURCE, encoding="utf-8")

    probe_log = repo_root / "probe.log"
    probe_pkg = repo_root / "gen" / "test-probe" / "test_probe"
    probe_pkg.mkdir(parents=True)
    (probe_pkg / "__init__.py").write_text(_probe_source(probe_log), encoding="utf-8")

    committed_dir = repo_root / "verification" / "foo" / "generated-test"
    committed_dir.mkdir(parents=True)
    committed = committed_dir / "test_ac_foo_001.py"
    committed.write_text(
        _header() + "\n\nimport foo\n\n\ndef test_committed():\n    assert foo.run() is not None\n",
        encoding="utf-8",
    )

    result = test_supply.supply(
        "comp-foo",
        "AC-FOO-001",
        repo_root,
        test_author=_make_author(repo_root / "author.log"),
    )

    assert probe_log.is_file()
    lines = [ln for ln in probe_log.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1

    path = field(result, "path")
    assert path is not None
    assert Path(path).resolve() == committed.resolve()

    assert field(result, "failure_origin") is None