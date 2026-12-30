# hotdocs-criterion: sha256:b6182d8bc9f58e117aec4c93a4f7408d1d79527e204139075795dcb3f588e4d7
import hashlib
import json
from pathlib import Path

import test_supply


COMPONENT_ID = "comp-foo"
CRITERION_ID = "AC-FOO-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _bundle_values():
    return {
        "criterion_text": "c",
        "requirement_text": "r",
        "interface": "i",
        "glossary": "g",
        "testing": "",
    }


def _correct_header():
    bundle = _bundle_values()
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
        "        'testing': " + repr("") + ",\n"
        "    }\n"
    )
    (base / "spec_bundle_assembler.py").write_text(src, encoding="utf-8")


def _write_probe(repo_root):
    base = repo_root / "gen" / "test-probe"
    base.mkdir(parents=True, exist_ok=True)
    src = (
        "import json\n"
        "\n"
        "LOG = " + repr(str(repo_root / "probe.log")) + "\n"
        "\n"
        "\n"
        "class _Report:\n"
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
        "    return _Report()\n"
    )
    (base / "test_probe.py").write_text(src, encoding="utf-8")


def _make_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_assembler(repo_root)
    _write_probe(repo_root)
    committed = repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py"
    assert not committed.exists()
    return repo_root


def _result(model_call_error, content):
    return {
        "model": "m",
        "seed": 0,
        "prompt_version": "v1",
        "cache_hit": False,
        "model_call_error": model_call_error,
        "file": None if content is None else {"path": "x", "content": content},
    }


def _author(repo_root, results):
    log = repo_root / "author.log"
    calls = {"n": 0}

    def test_author(bundle):
        with open(log, "a", encoding="utf-8") as f:
            f.write("call\n")
        i = calls["n"]
        calls["n"] += 1
        return results(i)

    return test_author


def _author_lines(repo_root):
    log = repo_root / "author.log"
    if not log.exists():
        return []
    return [line for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_network_error_then_sound_file_is_retried_once(tmp_path):
    repo_root = _make_repo(tmp_path)
    content = _correct_header() + "\n\n\ndef test_something():\n    assert True\n"

    def results(i):
        if i == 0:
            return _result({"category": "network", "message": "dropped"}, None)
        return _result(None, content)

    supplied = test_supply.supply(
        COMPONENT_ID, CRITERION_ID, repo_root, test_author=_author(repo_root, results)
    )

    assert len(_author_lines(repo_root)) == 2
    assert field(supplied, "failure_origin") is None


def test_network_error_twice_fails_with_test_origin(tmp_path):
    repo_root = _make_repo(tmp_path)

    def results(i):
        return _result({"category": "network", "message": "dropped"}, None)

    supplied = test_supply.supply(
        COMPONENT_ID, CRITERION_ID, repo_root, test_author=_author(repo_root, results)
    )

    assert len(_author_lines(repo_root)) == 2
    assert field(supplied, "failure_message") == "test authoring failed: network: dropped"
    assert field(supplied, "failure_origin") == "test"
    assert field(supplied, "path") is None


def test_auth_error_is_not_retried(tmp_path):
    repo_root = _make_repo(tmp_path)

    def results(i):
        return _result({"category": "auth", "message": "bad key"}, None)

    supplied = test_supply.supply(
        COMPONENT_ID, CRITERION_ID, repo_root, test_author=_author(repo_root, results)
    )

    assert len(_author_lines(repo_root)) == 1
    assert field(supplied, "failure_message") == "test authoring failed: auth: bad key"
    assert field(supplied, "failure_origin") == "test"
    assert field(supplied, "path") is None


def test_no_test_author_gives_none_failure(tmp_path):
    repo_root = _make_repo(tmp_path)

    supplied = test_supply.supply(COMPONENT_ID, CRITERION_ID, repo_root)

    assert field(supplied, "failure_message") == "test authoring failed: none: no test author"