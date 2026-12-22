# hotdocs-criterion: sha256:fa42d46ddf981e7091f331202314c0297696455a32ab361e74c8a9bef806e5b6
import json
import sys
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


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root, log_path, marker_path):
    repo_root.mkdir(parents=True, exist_ok=True)

    # planted python adapter
    write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SOURCE)

    # one realizing component
    write(
        repo_root / "specs" / "components" / "x" / "component.md",
        "---\n"
        "id: comp-x\n"
        "title: X\n"
        "status: draft\n"
        "owners: [a]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# X\n",
    )
    write(repo_root / "gen" / "x" / "x.py", "def f():\n    return 1\n")

    # one capability with one generated-test scenario
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: Capability X\n"
        "status: draft\n"
        "owners: [a]\n"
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
        "```\n",
    )

    test_content = (
        "def test_x():\n"
        "    with open(" + repr(str(marker_path)) + ", 'a') as fh:\n"
        "        fh.write('ran\\n')\n"
        "    assert True\n"
    )

    author_source = (
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "CONTENT = " + repr(test_content) + "\n"
        "PATH = " + repr(TEST_PATH) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    cid = bundle.get('criterion_id') if isinstance(bundle, dict) else None\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write('author_test ' + json.dumps({'criterion_id': cid, 'model': model, 'seed': seed}) + '\\n')\n"
        "    if repo_root is not None:\n"
        "        target = Path(repo_root) / PATH\n"
        "        target.parent.mkdir(parents=True, exist_ok=True)\n"
        "        target.write_text(CONTENT, encoding='utf-8')\n"
        "    return {\n"
        "        'component_id': 'comp-x',\n"
        "        'criterion_id': cid,\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': PATH, 'content': CONTENT},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )
    write(repo_root / "gen" / "test-author" / "test_author.py", author_source)

    endpoint_source = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write('complete\\n')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'fake', 'model_call_error': None}\n"
    )
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", endpoint_source)


def read_log(log_path):
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def snapshot(root):
    result = {}
    for p in sorted(root.rglob("*")):
        if "__pycache__" in p.parts:
            continue
        rel = str(p.relative_to(root))
        if p.is_file():
            result[rel] = p.read_bytes()
        else:
            result[rel] = None
    return result


def test_ac_scenario_006(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)

    # --- Scenario 1: fresh run with model "m", seed 2 ---
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir()
    log_path = logs / "calls.log"
    marker_path = logs / "ran.log"
    build_fixture(repo_root, log_path, marker_path)

    record_path = repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"
    assert not record_path.exists()

    result = capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m", seed=2)

    # the scenario's test was authored and run
    calls = read_log(log_path)
    author_calls = [c for c in calls if c.startswith("author_test ")]
    assert author_calls, calls
    assert any(json.loads(c[len("author_test "):])["model"] == "m" for c in author_calls)
    assert marker_path.exists(), "the scenario's generated test was not run"
    assert "ran" in marker_path.read_text(encoding="utf-8")

    assert field(result, "hit") is False
    assert field(result, "reason") == "no record"
    report = field(result, "capability_scenario_report")
    assert report is not None
    assert list(report.keys()) == ["P-X"]
    entry = report["P-X"]
    assert entry["overall"] == "pass"
    scenarios = entry["scenarios"]
    assert len(scenarios) == 1
    assert scenarios[0]["id"] == "CS-X-001"
    assert scenarios[0]["kind"] == "generated-test"
    assert scenarios[0]["result"] == "pass"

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
    assert record["realizing_components"] == ["comp-x"]
    assert record["capability_scenario_report"]["P-X"]["overall"] == "pass"
    assert record["model"] == "m"
    assert record["seed"] == 2

    # --- Scenario 2: the record now exists, check is a hit ---
    check = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(check, "hit") is True
    assert field(check, "reason") is None
    assert field(check, "capability_scenario_report") == record["capability_scenario_report"]

    # --- Scenario 3: no record and model None ---
    repo_root2 = tmp_path / "repo2"
    logs2 = tmp_path / "logs2"
    logs2.mkdir()
    log_path2 = logs2 / "calls.log"
    marker_path2 = logs2 / "ran.log"
    build_fixture(repo_root2, log_path2, marker_path2)

    before = snapshot(repo_root2)
    with pytest.raises(capability_scenario_verifier.ModelRequiredError):
        capability_scenario_verifier.run_capability_gates("P-X", repo_root2, None)
    after = snapshot(repo_root2)

    assert read_log(log_path2) == []
    assert not marker_path2.exists()
    assert after == before
    assert not (repo_root2 / "verification" / "capabilities" / "P-X" / ".provenance.json").exists()