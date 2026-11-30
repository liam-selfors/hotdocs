# hotdocs-criterion: sha256:b207a0f276995d338275b2a77d416f9fd7de68ca171dfc83e2ca7a879d43edb3
import json
import os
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


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _build_repo(root, author_log, llm_log, marker):
    # planted python adapter
    _write(root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SRC)

    # realizing component (unsealed), with its code under gen/foo/
    _write(
        root / "specs" / "components" / "foo" / "component.md",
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
    _write(root / "gen" / "foo" / "foo.py", "def foo():\n    return 1\n")

    # capability with one generated-test scenario
    _write(
        root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: Capability X\n"
        "status: draft\n"
        "owners: [team-a]\n"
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
        "When foo is called\n"
        "Then it returns one\n"
        "```\n",
    )

    test_content = (
        "def test_x():\n"
        "    with open(" + repr(str(marker)) + ", 'a') as fh:\n"
        "        fh.write('ran\\n')\n"
        "    assert True\n"
    )

    # fake test-author
    _write(
        root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(" + repr(str(author_log)) + ", 'a') as fh:\n"
        "        fh.write(str(bundle['criterion_id']) + ' ' + str(model) + ' ' + str(seed) + '\\n')\n"
        "    return {\n"
        "        'component_id': 'comp-foo',\n"
        "        'criterion_id': bundle['criterion_id'],\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {\n"
        "            'path': " + repr("verification/capabilities/P-X/generated-test/test_cs_x_001.py") + ",\n"
        "            'content': " + repr(test_content) + ",\n"
        "        },\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )

    # fake llm-endpoint
    _write(
        root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(" + repr(str(llm_log)) + ", 'a') as fh:\n"
        "        fh.write(str(model) + '\\n')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'fake', 'model_call_error': None}\n",
    )


def _snapshot(root):
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for name in filenames:
            p = Path(dirpath) / name
            out[str(p.relative_to(root))] = p.read_bytes()
    return out


def test_ac_scenario_006_run_records_then_check_hits(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    author_log = tmp_path / "author.log"
    llm_log = tmp_path / "llm.log"
    marker = tmp_path / "ran.marker"
    _build_repo(repo_root, author_log, llm_log, marker)

    record_path = repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"
    assert not record_path.exists()

    result = capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m", seed=2)

    # the scenario's test was authored and run
    assert author_log.is_file()
    assert author_log.read_text().split("\n")[0].split(" ")[0] == "CS-X-001"
    assert marker.is_file(), "the scenario's generated test was not run"

    assert field(result, "hit") is False
    report = field(result, "capability_scenario_report")
    entry = field(report, "P-X")
    assert field(entry, "overall") == "pass"
    scenarios = list(field(entry, "scenarios"))
    ids = [field(s, "id") for s in scenarios]
    assert "CS-X-001" in ids
    sc = scenarios[ids.index("CS-X-001")]
    assert field(sc, "result") == "pass"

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
    assert record["realizing_components"] == ["comp-foo"]
    assert record["model"] == "m"
    assert record["seed"] == 2
    rec_report = record["capability_scenario_report"]
    assert list(rec_report.keys()) == ["P-X"]
    assert rec_report["P-X"]["overall"] == "pass"
    rec_ids = [s["id"] for s in rec_report["P-X"]["scenarios"]]
    assert "CS-X-001" in rec_ids
    assert rec_report["P-X"]["scenarios"][rec_ids.index("CS-X-001")]["result"] == "pass"

    # that record now exists: a check hits
    check = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(check, "hit") is True
    check_report = field(check, "capability_scenario_report")
    assert field(field(check_report, "P-X"), "overall") == "pass"


def test_ac_scenario_006_model_none_raises_without_side_effects(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    author_log = tmp_path / "author.log"
    llm_log = tmp_path / "llm.log"
    marker = tmp_path / "ran.marker"
    _build_repo(repo_root, author_log, llm_log, marker)

    before = _snapshot(repo_root)

    with pytest.raises(capability_scenario_verifier.ModelRequiredError):
        capability_scenario_verifier.run_capability_gates("P-X", repo_root, None, seed=2)

    assert not author_log.exists(), "fake test-author was called"
    assert not llm_log.exists(), "fake llm-endpoint was called"
    assert not marker.exists(), "a scenario test was run"
    assert not (repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json").exists()
    assert _snapshot(repo_root) == before