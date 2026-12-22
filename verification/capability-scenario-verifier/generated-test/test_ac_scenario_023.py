# hotdocs-criterion: sha256:fde64dab92732a3c186de520d69bef85e576fc59b2c79bee6cd79c7547ceff9f
import json
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


KIND_PYTHON = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)


FAKE_AUTHOR_TAIL = r'''

def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):
    cid = bundle["criterion_id"]
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(cid + "\n")
    with open(LOG, encoding="utf-8") as fh:
        calls = [line.strip() for line in fh if line.strip()]
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True, ensure_ascii=False, separators=(",", ":"),
    )
    header = "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()
    if cid == "CS-X-002" and calls.count("CS-X-002") == 1:
        body = "def test_x():\n    assert False\n"
    else:
        body = "def test_x():\n    assert True\n"
    rel = "verification/capabilities/P-X/generated-test/test_" + cid.lower().replace("-", "_") + ".py"
    content = header + "\n" + body
    if repo_root is not None:
        target = Path(repo_root) / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    return {
        "component_id": "P-X",
        "criterion_id": cid,
        "model": model,
        "seed": seed,
        "prompt_version": "v1",
        "cache_hit": False,
        "file": {"path": rel, "content": content},
        "model_call_error": None,
        "repair_attempts": 0,
        "probe_findings": [],
    }
'''


FAKE_ENDPOINT = (
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\", \"model_call_error\": None}\n"
)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "author_log.txt"
    log.write_text("", encoding="utf-8")

    write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON)

    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(repo_root / "gen" / "foo" / "foo.py", "def run():\n    return 1\n")

    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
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
        "When it runs\n"
        "Then it returns one\n"
        "```\n"
        "\n"
        "### CS-X-002\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given another foo\n"
        "When it runs twice\n"
        "Then it still returns one\n"
        "```\n",
    )

    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "import hashlib\n"
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log)) + "\n"
        + FAKE_AUTHOR_TAIL,
    )
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", FAKE_ENDPOINT)
    return repo_root, log


def read_log(log):
    return [line.strip() for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def record_path(repo_root):
    return repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"


def results_by_id(report):
    entry = field(report, "P-X")
    return {field(s, "id"): field(s, "result") for s in field(entry, "scenarios")}


def test_ac_scenario_023_rerun_sets_aside_failed_tests_and_requires_model(tmp_path):
    repo_root, log = build_repo(tmp_path)

    # Given: a first run makes the record, with CS-X-001 pass and CS-X-002 fail.
    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")
    rec_file = record_path(repo_root)
    assert rec_file.is_file()
    record = json.loads(rec_file.read_text(encoding="utf-8"))
    assert results_by_id(record["capability_scenario_report"]) == {
        "CS-X-001": "pass",
        "CS-X-002": "fail",
    }
    check = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(check, "hit") is True
    calls_before = len(read_log(log))

    # When: rerun with "m2".
    result = capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, "m2", rerun=True
    )

    # Then: author_test called again for CS-X-002 only.
    assert read_log(log)[calls_before:] == ["CS-X-002"]
    assert field(result, "hit") is False
    assert field(result, "reason") == "rerun requested"
    report = field(result, "capability_scenario_report")
    assert field(field(report, "P-X"), "overall") == "pass"
    record = json.loads(rec_file.read_text(encoding="utf-8"))
    assert record["capability_scenario_report"] == report
    assert record["model"] == "m2"

    # Given that passing record, when rerun with "m3": no author call.
    calls_before = len(read_log(log))
    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m3", rerun=True)
    assert read_log(log)[calls_before:] == []
    record = json.loads(rec_file.read_text(encoding="utf-8"))
    assert record["model"] == "m3"

    # Given that record, rerun with no model raises and changes nothing.
    before_bytes = rec_file.read_bytes()
    with pytest.raises(capability_scenario_verifier.ModelRequiredError):
        capability_scenario_verifier.run_capability_gates("P-X", repo_root, rerun=True)
    assert rec_file.read_bytes() == before_bytes