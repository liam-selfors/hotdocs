# hotdocs-criterion: sha256:817c44fbf91d8c5484e4367319749250d2f6e239b19495cf6b81f624f12cc2da
import json
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


KIND_PYTHON_SRC = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)


def _fake_test_author_src(log_path):
    return (
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, repo_root=None, llm_backend=None):\n"
        "    cid = bundle[\"criterion_id\"]\n"
        "    with open(LOG, \"a\", encoding=\"utf-8\") as fh:\n"
        "        fh.write(\"author_test \" + str(cid) + \"\\n\")\n"
        "    rel = \"verification/capabilities/P-X/generated-test/test_\" + cid.lower().replace(\"-\", \"_\") + \".py\"\n"
        "    content = \"def test_x():\\n    assert True\\n\"\n"
        "    if repo_root is not None:\n"
        "        target = Path(repo_root) / rel\n"
        "        target.parent.mkdir(parents=True, exist_ok=True)\n"
        "        target.write_text(content, encoding=\"utf-8\")\n"
        "    return {\n"
        "        \"component_id\": \"comp-x\",\n"
        "        \"criterion_id\": cid,\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": rel, \"content\": content},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n"
    )


FAKE_LLM_ENDPOINT_SRC = (
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    return {\"text\": \"PASS\", \"model\": model, \"backend\": \"fake\",\n"
    "            \"model_call_error\": None}\n"
)


def _build_repo(repo_root, log_path):
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SRC)
    _write(repo_root / "gen" / "test-author" / "test_author.py",
           _fake_test_author_src(log_path))
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
           FAKE_LLM_ENDPOINT_SRC)

    _write(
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
    _write(repo_root / "gen" / "x" / "x.py", "def run():\n    return 1\n")

    _write(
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
        "Then it works\n"
        "```\n",
    )


def _record_path(repo_root):
    return repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"


def _rewrite(repo_root, **changes):
    path = _record_path(repo_root)
    record = json.loads(path.read_text(encoding="utf-8"))
    record.update(changes)
    path.write_text(json.dumps(record, indent=2), encoding="utf-8")
    return record


def test_ac_scenario_018(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "author.log"
    _build_repo(repo_root, log_path)

    # A current record.
    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")
    assert _record_path(repo_root).is_file()
    assert log_path.is_file()

    first = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(first, "hit") is True, field(first, "reason")

    current_gate = capability_scenario_verifier.GATE_VERSION

    # 1. An environment failure recorded.
    env_entry = {"id": "CS-X-001", "kind": "generated-test", "result": "fail",
                 "reason": "auth: 401 from backend", "environment": True}
    env_report = {"P-X": {"overall": "fail", "scenarios": [env_entry]}}
    _rewrite(repo_root, gate_version=current_gate,
             capability_scenario_report=env_report)

    result = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment failure recorded"
    assert field(result, "capability_scenario_report") is None

    # 2. The same entry with no "environment" key: a failing report is a hit.
    plain_entry = {"id": "CS-X-001", "kind": "generated-test", "result": "fail",
                   "reason": "auth: 401 from backend"}
    plain_report = {"P-X": {"overall": "fail", "scenarios": [plain_entry]}}
    _rewrite(repo_root, gate_version=current_gate,
             capability_scenario_report=plain_report)

    result = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(result, "hit") is True
    assert field(result, "reason") is None
    assert field(result, "capability_scenario_report") == plain_report

    # 3. The same record with an old gate version.
    _rewrite(repo_root, gate_version="capability_scenario_verifier@4.0.0")

    result = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "gate version differs"
    assert field(result, "capability_scenario_report") is None