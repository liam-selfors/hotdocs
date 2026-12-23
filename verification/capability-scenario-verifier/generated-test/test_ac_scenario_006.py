# hotdocs-criterion: sha256:f36c620109fec9438c108caed1af7b1be8d4e4aef1d222764150091df4f403b7
import json
import os
from pathlib import Path

import pytest

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


KIND_PYTHON_SOURCE = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)

TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
TEST_CONTENT = "def test_x():\n    assert True\n"


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_repo(repo_root, log_path):
    # A realizing (unsealed) component and its code.
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    _write(repo_root / "gen" / "foo" / "foo.py", "def f():\n    return 1\n")

    # The capability with one generated-test scenario.
    _write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: Capability X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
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
        "Given a foo\n"
        "When it is used\n"
        "Then it works\n"
        "```\n",
    )

    # Planted python adapter.
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SOURCE)

    # Fake test-author.
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "PATH = " + repr(TEST_PATH) + "\n"
        "CONTENT = " + repr(TEST_CONTENT) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'fn': 'author_test', 'criterion_id': bundle['criterion_id'],\n"
        "                             'model': model, 'seed': seed}) + '\\n')\n"
        "    if repo_root is not None:\n"
        "        target = Path(repo_root) / PATH\n"
        "        target.parent.mkdir(parents=True, exist_ok=True)\n"
        "        target.write_text(CONTENT, encoding='utf-8')\n"
        "    return {\n"
        "        'component_id': 'comp-foo',\n"
        "        'criterion_id': bundle['criterion_id'],\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': PATH, 'content': CONTENT},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )

    # Fake llm-endpoint.
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'fn': 'complete', 'model': model}) + '\\n')\n"
        "    return {'text': 'PASS', 'model': model, 'backend': 'fake',\n"
        "            'model_call_error': None}\n",
    )


def _log_lines(log_path):
    if not log_path.exists():
        return []
    return [json.loads(l) for l in log_path.read_text(encoding="utf-8").splitlines() if l.strip()]


def _snapshot(root):
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for name in filenames:
            p = Path(dirpath) / name
            out[str(p.relative_to(root))] = p.read_bytes()
    return out


def test_run_then_check_hit(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_repo(repo_root, log_path)

    record_path = repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"
    assert not record_path.exists()

    result = capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m", seed=2)

    # The scenario's test was authored (and so run).
    calls = [c for c in _log_lines(log_path) if c["fn"] == "author_test"]
    assert len(calls) >= 1
    assert calls[0]["criterion_id"] == "CS-X-001"
    assert calls[0]["model"] == "m"
    assert calls[0]["seed"] == 2

    assert field(result, "hit") is False
    report = field(result, "capability_scenario_report")
    entry = field(report, "P-X") if not isinstance(report, dict) else report["P-X"]
    assert field(entry, "overall") == "pass"
    scenarios = field(entry, "scenarios")
    assert len(scenarios) == 1
    assert field(scenarios[0], "id") == "CS-X-001"
    assert field(scenarios[0], "kind") == "generated-test"
    assert field(scenarios[0], "result") == "pass"

    assert record_path.is_file()
    record = json.loads(record_path.read_text(encoding="utf-8"))
    assert isinstance(record, dict)
    assert set(record.keys()) == {
        "capability_id",
        "gate_version",
        "content_hash",
        "environment",
        "realizing_components",
        "capability_scenario_report",
        "model",
        "seed",
    }
    assert record["capability_id"] == "P-X"
    assert record["gate_version"] == capability_scenario_verifier.GATE_VERSION
    assert record["realizing_components"] == ["comp-foo"]
    assert record["capability_scenario_report"]["P-X"]["overall"] == "pass"
    assert record["model"] == "m"
    assert record["seed"] == 2

    # Given that record now exists, the check is a hit.
    check = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(check, "hit") is True
    assert field(check, "reason") is None


def test_model_none_raises_without_calls_or_writes(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_repo(repo_root, log_path)

    before = _snapshot(repo_root)

    with pytest.raises(capability_scenario_verifier.ModelRequiredError):
        capability_scenario_verifier.run_capability_gates("P-X", repo_root, None, seed=2)

    assert _log_lines(log_path) == []
    assert not (repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json").exists()
    after = _snapshot(repo_root)
    assert after == before