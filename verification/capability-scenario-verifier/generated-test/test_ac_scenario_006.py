# hotdocs-criterion: sha256:83e868c64a8d31347a58fa6062288d3b0ba0a55259ac70ecb07163b15831bf41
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
    path.write_text(text, encoding="utf-8")


def build_repo(repo_root, marker, author_log, endpoint_log):
    repo_root = Path(repo_root)
    repo_root.mkdir(parents=True, exist_ok=True)

    # The planted python adapter.
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # One realizing component.
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(
        repo_root / "gen" / "foo" / "foo.py",
        "def foo():\n"
        "    return 1\n",
    )

    # One capability with one generated-test scenario.
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "---\n"
        "\n"
        "# X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a foo\n"
        "When foo is called\n"
        "Then it returns 1\n"
        "```\n",
    )

    # The passing test the fake author returns; it leaves a mark when run.
    test_content = (
        "def test_x():\n"
        "    with open(" + repr(str(marker)) + ", 'a') as f:\n"
        "        f.write('ran')\n"
        "    assert True\n"
    )

    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "import json\n"
        "\n"
        "LOG = " + repr(str(author_log)) + "\n"
        "CONTENT = " + repr(test_content) + "\n"
        "PATH = " + repr("verification/capabilities/P-X/generated-test/test_cs_x_001.py") + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'criterion_id': bundle['criterion_id'], 'model': model, 'seed': seed}))\n"
        "        f.write(chr(10))\n"
        "    return {\n"
        "        'component_id': bundle.get('component_id') if isinstance(bundle, dict) else None,\n"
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

    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "import json\n"
        "\n"
        "LOG = " + repr(str(endpoint_log)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, backend=None, **params):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'model': model}))\n"
        "        f.write(chr(10))\n"
        "    return {'text': 'PASS', 'model': model, 'backend': 'fake', 'model_call_error': None}\n",
    )
    return repo_root


def snapshot(root):
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for name in filenames:
            p = Path(dirpath) / name
            out[str(p.relative_to(root))] = p.read_bytes()
        out[str(Path(dirpath).relative_to(root)) + "/"] = b""
    return out


def read_log(path):
    path = Path(path)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_scenario_006(tmp_path):
    # --- Given no record, one realizing component, one generated-test scenario
    repo_root = tmp_path / "repo"
    marker = tmp_path / "marker.txt"
    author_log = tmp_path / "author.log"
    endpoint_log = tmp_path / "endpoint.log"
    build_repo(repo_root, marker, author_log, endpoint_log)

    record_path = repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"
    assert not record_path.exists()

    result = capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m", seed=2)

    # The scenario's test is run.
    assert marker.exists(), "the scenario's generated test was not run"
    assert "ran" in marker.read_text(encoding="utf-8")
    calls = read_log(author_log)
    assert len(calls) == 1
    assert calls[0]["criterion_id"] == "CS-X-001"
    assert calls[0]["model"] == "m"

    assert field(result, "hit") is False
    report = field(result, "capability_scenario_report")
    assert report is not None
    if isinstance(report, dict):
        assert set(report.keys()) == {"P-X"}
        entry = report["P-X"]
    else:
        entry = getattr(report, "P-X")
    assert field(entry, "overall") == "pass"
    scenarios = field(entry, "scenarios")
    assert len(scenarios) == 1
    assert field(scenarios[0], "id") == "CS-X-001"
    assert field(scenarios[0], "kind") == "generated-test"
    assert field(scenarios[0], "result") == "pass"

    # The record exists with exactly the documented fields.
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
    assert record["model"] == "m"
    assert record["seed"] == 2
    assert record["capability_scenario_report"]["P-X"]["overall"] == "pass"

    # --- Given that record now exists
    check = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(check, "hit") is True

    # --- Given no record and model None
    repo2 = tmp_path / "repo2"
    marker2 = tmp_path / "marker2.txt"
    author_log2 = tmp_path / "author2.log"
    endpoint_log2 = tmp_path / "endpoint2.log"
    build_repo(repo2, marker2, author_log2, endpoint_log2)
    before = snapshot(repo2)

    with pytest.raises(capability_scenario_verifier.ModelRequiredError):
        capability_scenario_verifier.run_capability_gates("P-X", repo2, None)

    # No fake module was called.
    assert not author_log2.exists()
    assert not endpoint_log2.exists()
    assert not marker2.exists()
    # No file was written.
    assert not (repo2 / "verification" / "capabilities" / "P-X" / ".provenance.json").exists()
    after = snapshot(repo2)
    assert after == before