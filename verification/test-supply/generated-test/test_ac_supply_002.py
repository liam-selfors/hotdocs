# hotdocs-criterion: sha256:8d3097d3727695ba855afe748cc8e564cd99b7972a92b9b86365fbed26163fb3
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


def _write_stand_ins(repo_root):
    repo_root = Path(repo_root)

    assembler_dir = repo_root / "gen" / "spec-bundle-assembler"
    assembler_dir.mkdir(parents=True, exist_ok=True)
    assembler_src = (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-001',\n"
        "        'criterion_text': " + repr("c") + ",\n"
        "        'requirement_text': " + repr("r") + ",\n"
        "        'interface': " + repr("i") + ",\n"
        "        'glossary': " + repr("g") + ",\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': " + repr("") + ",\n"
        "        'fixtures': {},\n"
        "    }\n"
    )
    (assembler_dir / "spec_bundle_assembler.py").write_text(assembler_src, encoding="utf-8")

    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    probe_src = (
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
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'module_name': module_name, 'kwargs': kwargs}, default=str) + '\\n')\n"
        "    return _Report()\n"
    )
    (probe_dir / "test_probe.py").write_text(probe_src, encoding="utf-8")


def _make_author(repo_root, responses):
    """responses: list of (model_call_error, content-or-None); the last repeats."""
    log = Path(repo_root) / "author.log"
    calls = []

    def author(bundle):
        index = min(len(calls), len(responses) - 1)
        calls.append(1)
        with open(log, "a", encoding="utf-8") as fh:
            fh.write("call\n")
        error, content = responses[index]
        return {
            "model": "m",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": error,
            "file": None if content is None else {"path": "x", "content": content},
        }

    return author


def _author_lines(repo_root):
    log = Path(repo_root) / "author.log"
    if not log.is_file():
        return 0
    return len([line for line in log.read_text(encoding="utf-8").splitlines() if line.strip()])


def _committed(repo_root):
    return Path(repo_root) / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py"


def test_network_error_then_success_retries_once(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_stand_ins(repo_root)
    assert not _committed(repo_root).exists()

    body = (
        _correct_header() + "\n"
        "import test_supply\n"
        "\n"
        "\n"
        "def test_something():\n"
        "    assert test_supply.supply is not None\n"
    )
    author = _make_author(
        repo_root,
        [
            ({"category": "network", "message": "dropped"}, None),
            (None, body),
        ],
    )

    result = test_supply.supply(COMPONENT_ID, CRITERION_ID, repo_root, test_author=author)

    assert _author_lines(repo_root) == 2
    assert field(result, "failure_origin") is None


def test_network_error_twice_fails_with_test_origin(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_stand_ins(repo_root)

    author = _make_author(repo_root, [({"category": "network", "message": "dropped"}, None)])

    result = test_supply.supply(COMPONENT_ID, CRITERION_ID, repo_root, test_author=author)

    assert _author_lines(repo_root) == 2
    assert field(result, "failure_message") == "test authoring failed: network: dropped"
    assert field(result, "failure_origin") == "test"
    assert field(result, "path") is None


def test_auth_error_fails_without_retry(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_stand_ins(repo_root)

    author = _make_author(repo_root, [({"category": "auth", "message": "bad key"}, None)])

    result = test_supply.supply(COMPONENT_ID, CRITERION_ID, repo_root, test_author=author)

    assert _author_lines(repo_root) == 1
    assert field(result, "failure_message") == "test authoring failed: auth: bad key"
    assert field(result, "failure_origin") == "test"
    assert field(result, "path") is None


def test_no_test_author_and_no_committed_test(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_stand_ins(repo_root)
    assert not _committed(repo_root).exists()

    result = test_supply.supply(COMPONENT_ID, CRITERION_ID, repo_root)

    assert field(result, "failure_message") == "test authoring failed: none: no test author"