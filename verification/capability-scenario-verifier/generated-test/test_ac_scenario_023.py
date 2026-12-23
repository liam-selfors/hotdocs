# hotdocs-criterion: sha256:bc5f265d75fde4360e2758dd429e2132f660a4616ebe1431c3dcc66c0924354f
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


LLM_ENDPOINT_SRC = (
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    return {\"text\": \"ok\", \"model\": model, \"backend\": \"fake\", \"model_call_error\": None}\n"
)


AUTHOR_BODY = r'''

def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):
    cid = bundle["criterion_id"]
    log = Path(LOG)
    prior = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(cid + "\n")
    keys = ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    blob = json.dumps({k: bundle.get(k) for k in keys}, sort_keys=True,
                      ensure_ascii=False, separators=(",", ":"))
    digest = hashlib.sha256(blob.encode("utf-8")).hexdigest()
    header = "# hotdocs-criterion: sha256:" + digest + "\n"
    name = "test_" + cid.lower().replace("-", "_") + ".py"
    path = "verification/capabilities/P-X/generated-test/" + name
    body = "def test_x():\n    assert True\n"
    if cid == "CS-X-002" and cid not in prior:
        body = "def test_x():\n    assert False\n"
    return {
        "component_id": bundle.get("component_id"),
        "criterion_id": cid,
        "model": model,
        "seed": seed,
        "prompt_version": "v1",
        "cache_hit": False,
        "file": {"path": path, "content": header + body},
        "model_call_error": None,
        "repair_attempts": 0,
        "probe_findings": [],
    }
'''


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_repo(repo_root, log_path):
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SRC)
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", LLM_ENDPOINT_SRC)
    author_src = (
        "import hashlib\n"
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        + AUTHOR_BODY
    )
    _write(repo_root / "gen" / "test-author" / "test_author.py", author_src)

    _write(
        repo_root / "specs" / "components" / "x" / "component.md",
        "---\n"
        "id: comp-x\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# X\n",
    )
    _write(repo_root / "gen" / "x" / "x.py", "def f():\n    return 1\n")

    _write(
        repo_root / "specs" / "product" / "x.md",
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
        "\n"
        "### CS-X-002\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given another thing\n"
        "When it is used too\n"
        "Then it also works\n"
        "```\n",
    )


def _log_lines(log_path):
    if not log_path.exists():
        return []
    return log_path.read_text(encoding="utf-8").splitlines()


def _record(repo_root):
    path = repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _results(report):
    entry = report["P-X"]
    return {s["id"]: s["result"] for s in entry["scenarios"]}


def test_ac_scenario_023(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "author.log"
    _build_repo(repo_root, log_path)

    # Precondition: one run, giving a record with CS-X-001 pass and CS-X-002 fail.
    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")
    assert sorted(_log_lines(log_path)) == ["CS-X-001", "CS-X-002"]

    check = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(check, "hit") is True
    rec = _record(repo_root)
    assert _results(rec["capability_scenario_report"]) == {
        "CS-X-001": "pass",
        "CS-X-002": "fail",
    }

    # Scenario 1: rerun with model m2.
    before = len(_log_lines(log_path))
    result = capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, "m2", rerun=True
    )
    assert _log_lines(log_path)[before:] == ["CS-X-002"]
    assert field(result, "hit") is False
    assert field(result, "reason") == "rerun requested"
    report = field(result, "capability_scenario_report")
    assert report["P-X"]["overall"] == "pass"
    rec = _record(repo_root)
    assert rec["capability_scenario_report"] == report
    assert rec["model"] == "m2"

    # Scenario 2: rerun again on the passing record with model m3.
    before = len(_log_lines(log_path))
    capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, "m3", rerun=True
    )
    assert _log_lines(log_path)[before:] == []
    rec = _record(repo_root)
    assert rec["model"] == "m3"

    # Scenario 3: rerun with no model.
    record_path = repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"
    snapshot = record_path.read_bytes()
    with pytest.raises(capability_scenario_verifier.ModelRequiredError):
        capability_scenario_verifier.run_capability_gates("P-X", repo_root, rerun=True)
    assert record_path.read_bytes() == snapshot