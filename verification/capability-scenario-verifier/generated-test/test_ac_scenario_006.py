# hotdocs-criterion: sha256:91c663f170b97291acd340e81979c9c222097fb57c94c3daa83888f84bcc65ee
import json
import os
from pathlib import Path

import pytest

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


KIND_PYTHON_SOURCE = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)

TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def build_repo(repo_root, log_dir, marker):
    repo_root = Path(repo_root)
    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    author_log = log_dir / "author.log"
    complete_log = log_dir / "complete.log"

    # Realizing component.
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
    write(repo_root / "gen" / "x" / "x.py", "def x():\n    return 1\n")

    # Capability with one generated-test scenario.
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
        "When it runs\n"
        "Then it passes\n"
        "```\n",
    )

    # Planted python adapter.
    write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SOURCE)

    # The passing test the fake author returns; it records that it ran.
    test_content = (
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def test_x():\n"
        "    Path(" + repr(str(marker)) + ").write_text('ran')\n"
        "    assert True\n"
    )

    author_source = (
        "import json\n"
        "\n"
        "LOG = " + repr(str(author_log)) + "\n"
        "TEST_PATH = " + repr(TEST_PATH) + "\n"
        "TEST_CONTENT = " + repr(test_content) + "\n"
        "\n"
        "\n"
        "def _get(value, name):\n"
        "    return value[name] if isinstance(value, dict) else getattr(value, name)\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    criterion_id = _get(bundle, 'criterion_id')\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'criterion_id': criterion_id, 'model': model, 'seed': seed}) + '\\n')\n"
        "    return {\n"
        "        'component_id': 'comp-x',\n"
        "        'criterion_id': criterion_id,\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': TEST_PATH, 'content': TEST_CONTENT},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )
    write(repo_root / "gen" / "test-author" / "test_author.py", author_source)

    complete_source = (
        "LOG = " + repr(str(complete_log)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write('call\\n')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'fake', 'model_call_error': None}\n"
    )
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", complete_source)

    return author_log, complete_log


def snapshot(root):
    root = Path(root)
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        rel_dir = Path(dirpath).relative_to(root)
        out[str(rel_dir) + "/"] = None
        for name in filenames:
            p = Path(dirpath) / name
            out[str(p.relative_to(root))] = p.read_bytes()
    return out


def test_ac_scenario_006_run_writes_record_then_hits(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    marker = tmp_path / "marker_ran"
    author_log, complete_log = build_repo(repo_root, tmp_path / "logs", marker)

    record_path = repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"
    assert not record_path.exists()

    result = capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m", seed=2)

    # The scenario's test was run.
    assert marker.exists()
    assert author_log.exists()
    calls = [json.loads(line) for line in author_log.read_text().splitlines() if line.strip()]
    assert len(calls) >= 1
    assert all(c["criterion_id"] == "CS-X-001" for c in calls)
    assert all(c["model"] == "m" and c["seed"] == 2 for c in calls)

    assert field(result, "hit") is False
    report = field(result, "capability_scenario_report")
    assert list(report.keys()) == ["P-X"]
    entry = report["P-X"]
    assert field(entry, "overall") == "pass"
    scenarios = field(entry, "scenarios")
    assert len(scenarios) == 1
    assert field(scenarios[0], "id") == "CS-X-001"
    assert field(scenarios[0], "kind") == "generated-test"
    assert field(scenarios[0], "result") == "pass"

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
    assert isinstance(record["content_hash"], str) and record["content_hash"].startswith("sha256:")
    assert record["realizing_components"] == ["comp-x"]
    assert record["capability_scenario_report"]["P-X"]["overall"] == "pass"
    assert record["model"] == "m"
    assert record["seed"] == 2

    # Given that record now exists, the check is a hit.
    check = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(check, "hit") is True
    assert field(check, "capability_scenario_report") == record["capability_scenario_report"]


def test_ac_scenario_006_model_none_raises_before_anything(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    marker = tmp_path / "marker_ran"
    author_log, complete_log = build_repo(repo_root, tmp_path / "logs", marker)

    before = snapshot(repo_root)

    with pytest.raises(capability_scenario_verifier.ModelRequiredError):
        capability_scenario_verifier.run_capability_gates("P-X", repo_root, None)

    # No fake module was called.
    assert not author_log.exists()
    assert not complete_log.exists()
    assert not marker.exists()

    # No file was written.
    assert not (repo_root / "verification").exists()
    after = snapshot(repo_root)
    assert after == before