# hotdocs-criterion: sha256:68d524a2b6ee0566701e4cd9936710f46da883d81fdd2bd496f2ff01a55caf23
import json
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


ORIGINAL_VERSIONS = {"python": "3.14.6", "packages": {"a": "1.0", "b": "2.0"}}
CHANGED_VERSIONS = {"python": "3.14.7", "packages": {"b": "2.1", "c": "0.1"}}
OPAQUE_VERSIONS = {"python": "3.14.6", "packages": "sha256:ab"}

ORIGINAL_CODE = "VALUE = 1\n"
CHANGED_CODE = "VALUE = 2\n"


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def set_versions(repo_root, versions):
    write(repo_root / "gen" / "kind-python" / "versions.json", json.dumps(versions))


def build_fixture(repo_root):
    log_path = repo_root / "author_log.txt"

    adapter_src = (
        "import json\n"
        "import sys\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    versions = json.loads(Path(__file__).with_name('versions.json').read_text(encoding='utf-8'))\n"
        "    return {'ok': True, 'reason': '', 'versions': versions, 'lockfile_sha256': None,\n"
        "            'interpreter': sys.executable}\n"
    )
    write(repo_root / "gen" / "kind-python" / "kind_python.py", adapter_src)
    set_versions(repo_root, ORIGINAL_VERSIONS)

    test_path = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
    test_content = "def test_x():\n    assert True\n"
    author_src = (
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(bundle['criterion_id']) + '\\n')\n"
        "    return {\n"
        "        'component_id': 'comp-x',\n"
        "        'criterion_id': bundle['criterion_id'],\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': " + repr(test_path) + ", 'content': " + repr(test_content) + "},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )
    write(repo_root / "gen" / "test-author" / "test_author.py", author_src)

    endpoint_src = (
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'fake',\n"
        "            'model_call_error': None}\n"
    )
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", endpoint_src)

    component_md = (
        "---\n"
        "id: comp-x\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# X\n"
        "\n"
        "A component realizing P-X.\n"
    )
    write(repo_root / "specs" / "components" / "x" / "component.md", component_md)
    write(
        repo_root / "specs" / "components" / "x" / "interface" / "library.md",
        "# Library\n\n```\nvalue() -> int\n```\n",
    )
    write(repo_root / "gen" / "x" / "x.py", ORIGINAL_CODE)

    capability_md = (
        "---\n"
        "id: P-X\n"
        "title: Capability X\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Capability X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a thing\n"
        "When it is used\n"
        "Then it works\n"
        "```\n"
    )
    write(repo_root / "specs" / "product" / "x.md", capability_md)
    return log_path


def record_path(repo_root):
    return repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"


def check(repo_root):
    return capability_scenario_verifier.check_capability_provenance("P-X", repo_root)


def test_ac_scenario_020(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = build_fixture(repo_root)

    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")
    assert log_path.is_file()
    assert record_path(repo_root).is_file()

    # Sanity: nothing changed, so the check is a hit.
    fresh = check(repo_root)
    assert field(fresh, "hit") is True
    assert field(fresh, "reason") is None

    # Changed versions.
    set_versions(repo_root, CHANGED_VERSIONS)
    result = check(repo_root)
    assert field(result, "hit") is False
    assert field(result, "capability_scenario_report") is None
    assert field(result, "reason") == "environment differs"
    assert list(field(result, "environment_changes")) == [
        "python: a removed (1.0)",
        "python: b 2.0 -> 2.1",
        "python: c added (0.1)",
        "python: python 3.14.6 -> 3.14.7",
    ]

    # Packages become an opaque string.
    set_versions(repo_root, OPAQUE_VERSIONS)
    result = check(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"
    assert list(field(result, "environment_changes")) == ["python: packages changed"]

    # Original versions, but a lockfile appears.
    set_versions(repo_root, ORIGINAL_VERSIONS)
    lock = repo_root / "environments" / "python" / "requirements.lock"
    write(lock, "x==1\n")
    result = check(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"
    assert list(field(result, "environment_changes")) == ["python: lockfile changed"]
    lock.unlink()

    # Changed versions and changed code: content differs wins.
    set_versions(repo_root, CHANGED_VERSIONS)
    code = repo_root / "gen" / "x" / "x.py"
    code.write_text(CHANGED_CODE, encoding="utf-8")
    result = check(repo_root)
    assert field(result, "hit") is False
    assert field(result, "capability_scenario_report") is None
    assert field(result, "reason") == "content differs"
    assert list(field(result, "environment_changes")) == []

    # Undo everything.
    code.write_text(ORIGINAL_CODE, encoding="utf-8")
    set_versions(repo_root, ORIGINAL_VERSIONS)
    assert not lock.exists()

    rec_path = record_path(repo_root)
    original_record = json.loads(rec_path.read_text(encoding="utf-8"))

    for bad_model in ("--repo-root=/x", ""):
        record = dict(original_record)
        record["model"] = bad_model
        rec_path.write_text(json.dumps(record), encoding="utf-8")
        result = check(repo_root)
        assert field(result, "hit") is False, bad_model
        assert field(result, "capability_scenario_report") is None
        assert field(result, "reason") == "model is not a model id", bad_model

    record = dict(original_record)
    record["model"] = "claude-cli:m"
    rec_path.write_text(json.dumps(record), encoding="utf-8")
    result = check(repo_root)
    assert field(result, "hit") is True
    assert field(result, "reason") is None
    assert field(result, "capability_scenario_report") == original_record["capability_scenario_report"]

    # No record.
    rec_path.unlink()
    result = check(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "no record"