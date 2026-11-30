# hotdocs-criterion: sha256:e86c2b233f7db060a5f1a05b297342dc4805597dcec250eceeba1b2f965abd1e
import json
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


KIND_PYTHON_SRC = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)

FENCE = "`" * 3

PRODUCT_MD = (
    "---\n"
    "id: P-X\n"
    "title: X capability\n"
    "status: draft\n"
    "owners: [team]\n"
    "---\n"
    "\n"
    "# X capability\n"
    "\n"
    "### CS-X-001\n"
    "\n"
    "Covers: P-X\n"
    "Kind: generated-test\n"
    "\n"
    + FENCE + "gherkin\n"
    "Given the x component\n"
    "When it is used\n"
    "Then it works\n"
    + FENCE + "\n"
)

COMPONENT_MD = (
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

TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_repo(tmp_path, name):
    repo_root = tmp_path / name
    repo_root.mkdir()
    logs = tmp_path / (name + "-logs")
    logs.mkdir()
    author_log = logs / "author_test.log"
    complete_log = logs / "complete.log"
    marker = logs / "test_ran.log"

    _write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SRC)
    _write(repo_root / "specs" / "components" / "x" / "component.md", COMPONENT_MD)
    _write(repo_root / "gen" / "x" / "x.py", "def x():\n    return 1\n")
    _write(repo_root / "specs" / "product" / "x.md", PRODUCT_MD)

    generated_content = (
        "def test_x():\n"
        "    with open(" + repr(str(marker)) + ", 'a') as f:\n"
        "        f.write('ran\\n')\n"
        "    assert True\n"
    )

    author_src = (
        "import json\n"
        "\n"
        "LOG = " + repr(str(author_log)) + "\n"
        "CONTENT = " + repr(generated_content) + "\n"
        "PATH = " + repr(TEST_PATH) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    if isinstance(bundle, dict):\n"
        "        cid = bundle.get('criterion_id')\n"
        "    else:\n"
        "        cid = getattr(bundle, 'criterion_id', None)\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'criterion_id': cid, 'model': model}) + '\\n')\n"
        "    return {\n"
        "        'component_id': None,\n"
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
    _write(repo_root / "gen" / "test-author" / "test_author.py", author_src)

    complete_src = (
        "LOG = " + repr(str(complete_log)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write('call\\n')\n"
        "    return {\n"
        "        'text': 'verdict: pass',\n"
        "        'model': model,\n"
        "        'backend': 'fake',\n"
        "        'model_call_error': None,\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", complete_src)

    return repo_root, author_log, complete_log, marker


def snapshot(root):
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            out[str(p.relative_to(root))] = p.read_bytes()
    return out


def test_ac_scenario_006_fresh_run_writes_record_then_hit(tmp_path):
    repo_root, author_log, complete_log, marker = build_repo(tmp_path, "repo")
    record_path = repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"
    assert not record_path.exists()

    result = capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, "m", seed=2
    )

    # the scenario's test is run
    assert author_log.is_file()
    calls = [json.loads(line) for line in author_log.read_text().splitlines() if line.strip()]
    assert len(calls) >= 1
    assert calls[0]["criterion_id"] == "CS-X-001"
    assert calls[0]["model"] == "m"
    assert marker.is_file(), "the generated scenario test was not run"
    assert "ran" in marker.read_text()

    assert field(result, "hit") is False
    report = field(result, "capability_scenario_report")
    assert set(report.keys()) == {"P-X"}
    entry = report["P-X"]
    assert field(entry, "overall") == "pass"
    scenarios = field(entry, "scenarios")
    assert len(scenarios) == 1
    assert field(scenarios[0], "id") == "CS-X-001"
    assert field(scenarios[0], "kind") == "generated-test"
    assert field(scenarios[0], "result") == "pass"

    # the committed record
    assert record_path.is_file()
    record = json.loads(record_path.read_text())
    assert isinstance(record, dict)
    assert set(record.keys()) == {
        "capability_id",
        "gate_version",
        "content_hash",
        "realizing_components",
        "capability_scenario_report",
        "model",
        "seed",
    }
    assert record["capability_id"] == "P-X"
    assert record["gate_version"] == capability_scenario_verifier.GATE_VERSION
    assert isinstance(record["content_hash"], str) and record["content_hash"]
    assert record["realizing_components"] == ["comp-x"]
    assert record["capability_scenario_report"]["P-X"]["overall"] == "pass"
    assert record["model"] == "m"
    assert record["seed"] == 2

    # Given that record now exists: check is a hit
    check = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(check, "hit") is True
    check_report = field(check, "capability_scenario_report")
    assert check_report["P-X"]["overall"] == "pass"


def test_ac_scenario_006_model_none_raises_before_anything(tmp_path):
    repo_root, author_log, complete_log, marker = build_repo(tmp_path, "repo2")
    before = snapshot(repo_root)

    with pytest.raises(capability_scenario_verifier.ModelRequiredError):
        capability_scenario_verifier.run_capability_gates("P-X", repo_root, None, seed=2)

    assert not author_log.exists(), "fake test_author was called"
    assert not complete_log.exists(), "fake llm_endpoint was called"
    assert not marker.exists()
    after = snapshot(repo_root)
    assert after == before, "a file was written under repo_root"
    assert not (
        repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"
    ).exists()