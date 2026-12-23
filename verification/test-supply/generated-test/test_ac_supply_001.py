# hotdocs-criterion: sha256:a7d8cc9d4cfc8f1b6576e9ce5b54b462e6d1b7ca546f639b4f8184ba360835e4
import hashlib
import json
from pathlib import Path

import pytest

import test_supply


COMPONENT_ID = "comp-foo"
CRITERION_ID = "AC-FOO-001"

BUNDLE_TEXT = {
    "criterion_text": "c",
    "requirement_text": "r",
    "interface": "i",
    "glossary": "g",
    "testing": "",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def correct_header():
    payload = json.dumps(
        {k: BUNDLE_TEXT[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


ZERO_HEADER = "# hotdocs-criterion: sha256:" + ("0" * 64)

TEST_BODY = (
    "\n"
    "import test_foo\n"
    "\n"
    "\n"
    "def test_foo_runs():\n"
    "    assert test_foo.run() is None\n"
)

AUTHORED_BODY = (
    "\n"
    "import test_foo\n"
    "\n"
    "\n"
    "def test_foo_authored():\n"
    "    assert test_foo.run() == 1\n"
)


def write_assembler(repo_root):
    base = repo_root / "gen" / "spec-bundle-assembler"
    base.mkdir(parents=True, exist_ok=True)
    source = (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': " + repr("R-FOO-001") + ",\n"
        "        'criterion_text': " + repr(BUNDLE_TEXT["criterion_text"]) + ",\n"
        "        'requirement_text': " + repr(BUNDLE_TEXT["requirement_text"]) + ",\n"
        "        'interface': " + repr(BUNDLE_TEXT["interface"]) + ",\n"
        "        'glossary': " + repr(BUNDLE_TEXT["glossary"]) + ",\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': " + repr(BUNDLE_TEXT["testing"]) + ",\n"
        "        'fixtures': {},\n"
        "    }\n"
    )
    (base / "spec_bundle_assembler.py").write_text(source, encoding="utf-8")


def write_probe(repo_root):
    base = repo_root / "gen" / "test-probe"
    base.mkdir(parents=True, exist_ok=True)
    log_path = str(repo_root / "probe.log")
    source = (
        "import json\n"
        "\n"
        "GATE_VERSION = 'test-probe@1.6.0'\n"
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
    (base / "test_probe.py").write_text(source, encoding="utf-8")


def committed_path(repo_root):
    return repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py"


def write_committed(repo_root, content):
    path = committed_path(repo_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def make_author(repo_root, content):
    log_path = repo_root / "author.log"

    def stand_in(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "m",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {"path": "x", "content": content},
        }

    return stand_in


@pytest.fixture
def repo_root(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    write_assembler(root)
    write_probe(root)
    return root


def test_current_committed_test_is_used_without_authoring(repo_root):
    committed = write_committed(repo_root, correct_header() + "\n" + TEST_BODY)
    stand_in = make_author(repo_root, correct_header() + "\n" + AUTHORED_BODY)

    result = test_supply.supply(COMPONENT_ID, CRITERION_ID, repo_root, test_author=stand_in)

    path = field(result, "path")
    assert path is not None
    assert Path(path).resolve() == committed.resolve()
    assert field(result, "authored") is False
    assert field(result, "test_authoring") is None
    assert field(result, "failure_origin") is None
    assert not (repo_root / "author.log").exists()


@pytest.mark.parametrize(
    "first_line",
    ["import test_foo", ZERO_HEADER],
    ids=["no-header", "zero-hash-header"],
)
def test_stale_committed_test_is_authored_again(repo_root, first_line):
    write_committed(repo_root, first_line + "\n" + TEST_BODY)
    returned = correct_header() + "\n" + AUTHORED_BODY
    stand_in = make_author(repo_root, returned)

    result = test_supply.supply(COMPONENT_ID, CRITERION_ID, repo_root, test_author=stand_in)

    log_path = repo_root / "author.log"
    assert log_path.exists()
    lines = [line for line in log_path.read_text(encoding="utf-8").splitlines() if line]
    assert len(lines) == 1

    assert field(result, "authored") is True

    path = field(result, "path")
    assert path is not None
    resolved = Path(path).resolve()
    assert resolved.is_file()
    verification = (repo_root / "verification").resolve()
    assert resolved != verification
    assert verification not in resolved.parents
    assert resolved.read_text(encoding="utf-8") == returned