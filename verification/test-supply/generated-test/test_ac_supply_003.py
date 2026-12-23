# hotdocs-criterion: sha256:1040aff3eaf443be4bbf2be72d76cd0bd4f8ec104c3f057c80cea6236e5a3e7e
import hashlib
import json
from pathlib import Path

import test_supply


COMPONENT_ID = "comp-foo"
CRITERION_ID = "AC-FOO-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _bundle():
    return {
        "component_id": COMPONENT_ID,
        "criterion_id": CRITERION_ID,
        "covers": "R-FOO-001",
        "criterion_text": "c",
        "requirement_text": "r",
        "interface": "i",
        "glossary": "g",
        "testing": "",
    }


def _header():
    bundle = _bundle()
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _write_assembler(repo_root):
    base = repo_root / "gen" / "spec-bundle-assembler"
    base.mkdir(parents=True, exist_ok=True)
    source = (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-001',\n"
        "        'criterion_text': 'c',\n"
        "        'requirement_text': 'r',\n"
        "        'interface': 'i',\n"
        "        'glossary': 'g',\n"
        "        'testing': '',\n"
        "    }\n"
    )
    (base / "spec_bundle_assembler.py").write_text(source, encoding="utf-8")


def _write_probe(repo_root, mode, committed_source, findings):
    base = repo_root / "gen" / "test-probe"
    base.mkdir(parents=True, exist_ok=True)
    source = (
        "import json\n"
        "\n"
        "LOG = " + repr(str(repo_root / "probe.log")) + "\n"
        "COMMITTED = " + repr(committed_source) + "\n"
        "MODE = " + repr(mode) + "\n"
        "FINDINGS = " + repr(findings) + "\n"
        "\n"
        "\n"
        "class ProbeReport:\n"
        "    def __init__(self, ok, findings):\n"
        "        self.ok = ok\n"
        "        self.findings = findings\n"
        "        self.tests_run = 0\n"
        "        self.tests_reached = 0\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': [dict(f) for f in self.findings],\n"
        "                'tests_run': self.tests_run, 'tests_reached': self.tests_reached}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'module_name': module_name, 'kwargs': kwargs}, default=str) + '\\n')\n"
        "    if MODE == 'all' or test_source == COMMITTED:\n"
        "        return ProbeReport(False, [dict(x) for x in FINDINGS])\n"
        "    return ProbeReport(True, [])\n"
    )
    (base / "test_probe.py").write_text(source, encoding="utf-8")


def _write_committed(repo_root):
    content = _header() + "\n\n\ndef test_committed():\n    assert True\n"
    d = repo_root / "verification" / "foo" / "generated-test"
    d.mkdir(parents=True, exist_ok=True)
    (d / "test_ac_foo_001.py").write_text(content, encoding="utf-8")
    return content


def _make_author(repo_root):
    log = repo_root / "author.log"
    content = _header() + "\n\n\ndef test_authored():\n    assert True\n"

    def author(bundle):
        with open(log, "a", encoding="utf-8") as f:
            f.write("call\n")
        return {
            "model": "m",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {"path": "x", "content": content},
        }

    return author


def _lines(path):
    if not path.exists():
        return []
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_committed_failing_probe_is_authored_once_and_probe_gets_assets_and_drivers(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_assembler(repo_root)
    committed = _write_committed(repo_root)
    _write_probe(
        repo_root,
        "committed",
        committed,
        [{"kind": "undefined_name", "severity": "error", "line": 4, "message": "undefined name 'x'"}],
    )
    author = _make_author(repo_root)

    result = test_supply.supply(
        COMPONENT_ID,
        CRITERION_ID,
        repo_root,
        test_author=author,
        assets=["static/app.js"],
        drivers=["browser"],
    )

    assert len(_lines(repo_root / "author.log")) == 1
    assert field(result, "authored") is True
    assert field(result, "failure_origin") is None

    probe_lines = _lines(repo_root / "probe.log")
    assert probe_lines
    for line in probe_lines:
        entry = json.loads(line)
        assert entry["module_name"] == "foo"
        assert entry["kwargs"]["assets"] == ["static/app.js"]
        assert entry["kwargs"]["drivers"] == ["browser"]


def test_authored_test_still_failing_gives_test_failure_with_distinct_kinds(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_assembler(repo_root)
    committed = _write_committed(repo_root)
    _write_probe(
        repo_root,
        "all",
        committed,
        [
            {"kind": "undefined_name", "severity": "error", "line": 1, "message": "undefined name 'a'"},
            {"kind": "syntax_error", "severity": "error", "line": 2, "message": "invalid syntax"},
            {"kind": "undefined_name", "severity": "error", "line": 3, "message": "undefined name 'b'"},
        ],
    )
    author = _make_author(repo_root)

    result = test_supply.supply(
        COMPONENT_ID,
        CRITERION_ID,
        repo_root,
        test_author=author,
        assets=["static/app.js"],
        drivers=["browser"],
    )

    assert len(_lines(repo_root / "author.log")) == 1
    assert field(result, "failure_origin") == "test"
    assert field(result, "path") is None
    assert field(result, "failure_message") == "test failed its probe: undefined_name, syntax_error"