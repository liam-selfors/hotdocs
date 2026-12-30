# hotdocs-criterion: sha256:a36be1c32a1ffe2a91da90c1a4b05a5f20e5509f436a13fce94a22ed9aabc068
import hashlib
import json
from pathlib import Path

import pytest

import test_supply


COMPONENT_ID = "comp-foo"
CRITERION_ID = "AC-FOO-001"

BUNDLE_VALUES = {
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
        {k: BUNDLE_VALUES[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def zero_header():
    return "# hotdocs-criterion: sha256:" + "0" * 64


def plant_assembler(repo_root):
    d = repo_root / "gen" / "spec-bundle-assembler"
    d.mkdir(parents=True, exist_ok=True)
    src = (
        "import hashlib\n"
        "import json\n"
        "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': " + repr("R-FOO-001") + ",\n"
        "        'criterion_text': " + repr(BUNDLE_VALUES["criterion_text"]) + ",\n"
        "        'requirement_text': " + repr(BUNDLE_VALUES["requirement_text"]) + ",\n"
        "        'interface': " + repr(BUNDLE_VALUES["interface"]) + ",\n"
        "        'glossary': " + repr(BUNDLE_VALUES["glossary"]) + ",\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': " + repr(BUNDLE_VALUES["testing"]) + ",\n"
        "        'fixtures': {},\n"
        "    }\n"
    )
    (d / "spec_bundle_assembler.py").write_text(src, encoding="utf-8")


def plant_probe(repo_root):
    d = repo_root / "gen" / "test-probe"
    d.mkdir(parents=True, exist_ok=True)
    log_path = str(repo_root / "probe.log")
    src = (
        "import json\n"
        "\n"
        "GATE_VERSION = 'test-probe@1.7.0'\n"
        "LOG = " + repr(log_path) + "\n"
        "\n"
        "\n"
        "class ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "        self.tests_run = 1\n"
        "        self.tests_reached = 1\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings),\n"
        "                'tests_run': self.tests_run, 'tests_reached': self.tests_reached}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'module_name': module_name, 'kwargs': kwargs}, default=str) + '\\n')\n"
        "    return ProbeReport()\n"
    )
    (d / "test_probe.py").write_text(src, encoding="utf-8")


def committed_path(repo_root):
    return repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py"


def write_committed(repo_root, first_line):
    p = committed_path(repo_root)
    p.parent.mkdir(parents=True, exist_ok=True)
    body = (
        "import foo\n"
        "\n"
        "\n"
        "def test_foo():\n"
        "    assert foo.run() == 1\n"
    )
    if first_line is None:
        text = body
    else:
        text = first_line + "\n" + body
    p.write_text(text, encoding="utf-8")
    return p


def make_author(repo_root, content):
    log = repo_root / "author.log"

    def stand_in(bundle):
        with open(log, "a", encoding="utf-8") as f:
            f.write("called\n")
        return {
            "model": "m",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {"path": "x", "content": content},
        }

    return stand_in


def make_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_assembler(repo_root)
    plant_probe(repo_root)
    return repo_root


def test_current_committed_test_is_used_without_authoring(tmp_path):
    repo_root = make_repo(tmp_path)
    committed = write_committed(repo_root, correct_header())
    stand_in = make_author(repo_root, correct_header() + "\nimport foo\n\n\ndef test_x():\n    assert foo.run() == 2\n")

    result = test_supply.supply(COMPONENT_ID, CRITERION_ID, repo_root, test_author=stand_in)

    path = field(result, "path")
    assert path is not None
    assert Path(path).resolve() == committed.resolve()
    assert field(result, "authored") is False
    assert field(result, "test_authoring") is None
    assert field(result, "failure_origin") is None
    assert not (repo_root / "author.log").exists()


@pytest.mark.parametrize("first_line", [None, "zeros"], ids=["no-header", "zero-hash-header"])
def test_stale_committed_test_is_authored_again(tmp_path, first_line):
    repo_root = make_repo(tmp_path)
    header_line = zero_header() if first_line == "zeros" else None
    write_committed(repo_root, header_line)
    returned = (
        correct_header() + "\n"
        "import foo\n"
        "\n"
        "\n"
        "def test_authored():\n"
        "    assert foo.run() == 3\n"
    )
    stand_in = make_author(repo_root, returned)

    result = test_supply.supply(COMPONENT_ID, CRITERION_ID, repo_root, test_author=stand_in)

    log = repo_root / "author.log"
    assert log.exists()
    lines = [ln for ln in log.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1

    assert field(result, "authored") is True

    path = field(result, "path")
    assert path is not None
    p = Path(path).resolve()
    assert p.is_file()
    verification = (repo_root / "verification").resolve()
    assert verification != p and verification not in p.parents
    assert p.read_text(encoding="utf-8") == returned