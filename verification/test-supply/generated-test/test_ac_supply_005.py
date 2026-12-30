# hotdocs-criterion: sha256:e6e085a02632e1f947cfe3c316198fd6ba5505ae354c903d31b12a2473e06092
import hashlib
import json
from pathlib import Path

import pytest

import test_supply


A = {"model": "m", "seed": 0, "prompt_version": "v1", "cache_hit": False}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def bundle_for(criterion_text):
    return {
        "component_id": "comp-foo",
        "criterion_id": "AC-FOO-001",
        "covers": "R-FOO-001",
        "criterion_text": criterion_text,
        "requirement_text": "r",
        "interface": "i",
        "glossary": "g",
        "testing": "",
    }


def header_for(bundle):
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def plant_assembler(repo_root, criterion_text):
    d = repo_root / "gen" / "spec-bundle-assembler"
    d.mkdir(parents=True, exist_ok=True)
    src = (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-001',\n"
        "        'criterion_text': " + repr(criterion_text) + ",\n"
        "        'requirement_text': 'r',\n"
        "        'interface': 'i',\n"
        "        'glossary': 'g',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
    )
    (d / "spec_bundle_assembler.py").write_text(src, encoding="utf-8")


def plant_probe(repo_root, ok):
    d = repo_root / "gen" / "test-probe"
    d.mkdir(parents=True, exist_ok=True)
    log_path = str(repo_root / "probe.log")
    if ok:
        findings_src = "[]"
    else:
        findings_src = repr([{"kind": "test_bug", "severity": "error", "line": 1,
                              "message": "test_x failed before reaching the code under test"}])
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
        "        return {'ok': self.ok, 'findings': [dict(f) for f in self.findings],\n"
        "                'tests_run': self.tests_run, 'tests_reached': self.tests_reached}\n"
        "\n"
        "    def __getitem__(self, key):\n"
        "        return getattr(self, key)\n"
        "\n"
        "    def get(self, key, default=None):\n"
        "        return getattr(self, key, default)\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(" + repr(log_path) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'module_name': module_name, 'kwargs': kwargs}, default=str) + '\\n')\n"
        "    ok = " + repr(bool(ok)) + "\n"
        "    findings = " + findings_src + "\n"
        "    return ProbeReport(ok, findings, 1, 1 if ok else 0)\n"
    )
    (d / "test_probe.py").write_text(src, encoding="utf-8")


def make_author(repo_root, model_call_error, content):
    log = repo_root / "author.log"

    def test_author(bundle):
        with open(log, "a", encoding="utf-8") as fh:
            fh.write("call\n")
        return {
            "model": "m",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": model_call_error,
            "file": None if content is None else {"path": "x", "content": content},
        }

    return test_author


def committed_path(repo_root):
    return repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py"


def write_committed(repo_root, header):
    p = committed_path(repo_root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(header + "\n\n\ndef test_x():\n    assert True\n", encoding="utf-8")


def normalize_authoring(value):
    if value is None:
        return None
    return {k: field(value, k) for k in ("model", "seed", "prompt_version", "cache_hit")}


CASES = [
    "current_committed_passing",
    "no_committed_no_author",
    "model_call_error_auth",
    "probe_fails_every_time",
]


@pytest.mark.parametrize("case", CASES)
def test_authored_and_test_authoring(tmp_path, case):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_assembler(repo_root, "c")

    if case == "current_committed_passing":
        plant_probe(repo_root, ok=True)
        write_committed(repo_root, header_for(bundle_for("c")))
        author = make_author(repo_root, None, "def test_x():\n    assert True\n")
        result = test_supply.supply("comp-foo", "AC-FOO-001", repo_root, test_author=author)
        expected_authored, expected_authoring = False, None
    elif case == "no_committed_no_author":
        plant_probe(repo_root, ok=True)
        result = test_supply.supply("comp-foo", "AC-FOO-001", repo_root)
        expected_authored, expected_authoring = False, None
    elif case == "model_call_error_auth":
        plant_probe(repo_root, ok=True)
        author = make_author(repo_root, {"category": "auth", "message": "bad key"}, None)
        result = test_supply.supply("comp-foo", "AC-FOO-001", repo_root, test_author=author)
        expected_authored, expected_authoring = True, A
    else:
        plant_probe(repo_root, ok=False)
        author = make_author(repo_root, None, "def test_x():\n    assert True\n")
        result = test_supply.supply("comp-foo", "AC-FOO-001", repo_root, test_author=author)
        expected_authored, expected_authoring = True, A

    assert field(result, "authored") is expected_authored
    assert normalize_authoring(field(result, "test_authoring")) == expected_authoring


def test_non_ascii_criterion_text_header_is_current(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_assembler(repo_root, "café")
    plant_probe(repo_root, ok=True)
    write_committed(repo_root, header_for(bundle_for("café")))
    author = make_author(repo_root, None, "def test_x():\n    assert True\n")

    result = test_supply.supply("comp-foo", "AC-FOO-001", repo_root, test_author=author)

    assert not (repo_root / "author.log").exists()
    assert field(result, "authored") is False