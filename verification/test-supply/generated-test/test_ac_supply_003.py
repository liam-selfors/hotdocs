# hotdocs-criterion: sha256:3e26c6c4755cdfd94e42ab226f699a81f072205dd2dad215bb65753016e05542
import hashlib
import json
from pathlib import Path

import test_supply


COMPONENT_ID = "comp-foo"
CRITERION_ID = "AC-FOO-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def correct_header():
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


def committed_source():
    return correct_header() + "\n\n\ndef test_committed():\n    assert True\n"


def authored_source():
    return correct_header() + "\n\n\ndef test_authored():\n    assert 1 == 1\n"


def write_assembler(repo_root):
    d = repo_root / "gen" / "spec-bundle-assembler"
    d.mkdir(parents=True, exist_ok=True)
    src = (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': " + repr("R-FOO-001") + ",\n"
        "        'criterion_text': " + repr("c") + ",\n"
        "        'requirement_text': " + repr("r") + ",\n"
        "        'interface': " + repr("i") + ",\n"
        "        'glossary': " + repr("g") + ",\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': " + repr("") + ",\n"
        "        'fixtures': {},\n"
        "    }\n"
    )
    (d / "spec_bundle_assembler.py").write_text(src, encoding="utf-8")


def write_probe(repo_root, mode, committed):
    d = repo_root / "gen" / "test-probe"
    d.mkdir(parents=True, exist_ok=True)
    log_path = str(repo_root / "probe.log")
    src = (
        "import json\n"
        "\n"
        "_LOG = " + repr(log_path) + "\n"
        "_MODE = " + repr(mode) + "\n"
        "_COMMITTED = " + repr(committed) + "\n"
        "\n"
        "\n"
        "class _Report:\n"
        "    def __init__(self, ok, findings):\n"
        "        self.ok = ok\n"
        "        self.findings = findings\n"
        "        self.tests_run = 0\n"
        "        self.tests_reached = 0\n"
        "\n"
        "    def __getitem__(self, key):\n"
        "        return getattr(self, key)\n"
        "\n"
        "    def get(self, key, default=None):\n"
        "        return getattr(self, key, default)\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': [dict(f) for f in self.findings],\n"
        "                'tests_run': self.tests_run, 'tests_reached': self.tests_reached}\n"
        "\n"
        "\n"
        "def _finding(kind):\n"
        "    return {'kind': kind, 'severity': 'error', 'line': None, 'message': kind + ' found'}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'module_name': module_name, 'kwargs': kwargs}, default=str) + '\\n')\n"
        "    if _MODE == 'committed_only':\n"
        "        if test_source == _COMMITTED:\n"
        "            return _Report(False, [_finding('undefined_name')])\n"
        "        return _Report(True, [])\n"
        "    return _Report(False, [_finding('undefined_name'), _finding('syntax_error'), _finding('undefined_name')])\n"
    )
    (d / "test_probe.py").write_text(src, encoding="utf-8")


def write_committed(repo_root, text):
    d = repo_root / "verification" / "foo" / "generated-test"
    d.mkdir(parents=True, exist_ok=True)
    (d / "test_ac_foo_001.py").write_bytes(text.encode("utf-8"))


def make_author(repo_root, content):
    log = repo_root / "author.log"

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


def read_lines(path):
    if not path.exists():
        return []
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_committed_failing_probe_is_authored_once_and_probed_with_assets_and_drivers(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    committed = committed_source()
    write_assembler(repo_root)
    write_probe(repo_root, "committed_only", committed)
    write_committed(repo_root, committed)
    author = make_author(repo_root, authored_source())

    result = test_supply.supply(
        COMPONENT_ID,
        CRITERION_ID,
        repo_root,
        test_author=author,
        assets=["static/app.js"],
        drivers=["browser"],
    )

    assert len(read_lines(repo_root / "author.log")) == 1
    assert field(result, "authored") is True
    assert field(result, "failure_origin") is None

    probe_lines = read_lines(repo_root / "probe.log")
    assert len(probe_lines) >= 1
    for line in probe_lines:
        entry = json.loads(line)
        assert entry["module_name"] == "foo"
        assert list(entry["kwargs"]["assets"]) == ["static/app.js"]
        assert list(entry["kwargs"]["drivers"]) == ["browser"]


def test_authored_test_still_failing_is_not_authored_again(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    committed = committed_source()
    write_assembler(repo_root)
    write_probe(repo_root, "always", committed)
    write_committed(repo_root, committed)
    author = make_author(repo_root, authored_source())

    result = test_supply.supply(
        COMPONENT_ID,
        CRITERION_ID,
        repo_root,
        test_author=author,
    )

    assert len(read_lines(repo_root / "author.log")) == 1
    assert field(result, "failure_origin") == "test"
    assert field(result, "path") is None
    assert field(result, "failure_message") == "test failed its probe: undefined_name, syntax_error"