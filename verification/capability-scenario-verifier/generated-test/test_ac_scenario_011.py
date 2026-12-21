# hotdocs-criterion: sha256:76e6b96792be1218ec2ba45e50aa7c8283f6d26fa89d423d1a858eb696e9d18d
import json
from pathlib import Path

import pytest

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


class _SentinelBackend:
    def __repr__(self):
        return "SENTINEL_BACKEND_AC_SCENARIO_011"

    def __call__(self, prompt, model, **params):
        raise AssertionError("sentinel backend must never be called by a fake complete")


FENCED_REPLY = (
    "Verdict:\n```json\n"
    + json.dumps({"result": "pass", "rationale": "ok"})
    + "\n```\nDone."
)
BARE_REPLY = json.dumps({"result": "pass", "rationale": "ok"})


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_repo(tmp_path, reply_text, is_error):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "complete_calls.log"

    # Planted python adapter (test spec).
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # Realizing component comp-foo.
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
    _write(
        repo_root / "gen" / "foo" / "foo.py",
        "# MARKER_SOURCE\n"
        "def foo():\n"
        "    return " + repr("MARKER_SOURCE") + "\n",
    )

    # Capability P-X with one llm-judge scenario.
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
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given a foo holding MARKER_GHERKIN\n"
        "When foo is called\n"
        "Then it returns the marker\n"
        "```\n",
    )

    # Fake llm-endpoint.
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "REPLY_TEXT = " + repr(reply_text) + "\n"
        "IS_ERROR = " + repr(bool(is_error)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, \"a\", encoding=\"utf-8\") as f:\n"
        "        f.write(json.dumps({\"prompt\": prompt, \"model\": model,\n"
        "                            \"backend_id\": id(backend),\n"
        "                            \"backend_repr\": repr(backend)}) + \"\\n\")\n"
        "    if IS_ERROR:\n"
        "        return {\"text\": None, \"model\": model, \"backend\": \"fake\",\n"
        "                \"model_call_error\": {\"category\": \"network\", \"message\": \"backend down\"}}\n"
        "    return {\"text\": REPLY_TEXT, \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )

    # Fake test-author (not expected to be used by an llm-judge scenario).
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {\"component_id\": \"\", \"criterion_id\": bundle[\"criterion_id\"],\n"
        "            \"model\": model, \"seed\": seed, \"prompt_version\": \"v1\",\n"
        "            \"cache_hit\": False,\n"
        "            \"file\": {\"path\": \"verification/capabilities/P-X/generated-test/test_cs_x_001.py\",\n"
        "                     \"content\": \"def test_x():\\n    assert True\\n\"},\n"
        "            \"model_call_error\": None, \"repair_attempts\": 0, \"probe_findings\": []}\n",
    )

    return repo_root, log_path


def _read_calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _scenario(result):
    report = field(result, "capability_scenario_report")
    assert report is not None
    cap = report["P-X"] if isinstance(report, dict) else getattr(report, "P-X")
    scenarios = field(cap, "scenarios")
    matches = [s for s in scenarios if field(s, "id") == "CS-X-001"]
    assert len(matches) == 1, scenarios
    return matches[0]


def _run(repo_root):
    sentinel = _SentinelBackend()
    result = capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, "m", llm_backend=sentinel
    )
    return sentinel, result


def test_fenced_reply_single_call_with_markers_and_pass(tmp_path):
    repo_root, log_path = _build_repo(tmp_path, FENCED_REPLY, False)
    sentinel, result = _run(repo_root)

    calls = _read_calls(log_path)
    assert len(calls) == 1, calls
    call = calls[0]
    assert call["model"] == "m"
    assert call["backend_id"] == id(sentinel)
    assert call["backend_repr"] == repr(sentinel)
    assert "MARKER_SOURCE" in call["prompt"]
    assert "MARKER_GHERKIN" in call["prompt"]

    scenario = _scenario(result)
    assert field(scenario, "result") == "pass"
    assert field(scenario, "rationale") == "ok"


def test_bare_json_reply_passes(tmp_path):
    repo_root, log_path = _build_repo(tmp_path, BARE_REPLY, False)
    _sentinel, result = _run(repo_root)

    scenario = _scenario(result)
    assert field(scenario, "result") == "pass"
    assert field(scenario, "rationale") == "ok"


@pytest.mark.parametrize(
    "reply_text,is_error",
    [
        (None, True),
        ("not json", False),
        (json.dumps({"result": "maybe"}), False),
    ],
    ids=["model_call_error", "not_json", "result_maybe"],
)
def test_unusable_reply_fails_as_judge_unavailable(tmp_path, reply_text, is_error):
    repo_root, log_path = _build_repo(tmp_path, reply_text, is_error)
    _sentinel, result = _run(repo_root)

    scenario = _scenario(result)
    assert field(scenario, "result") == "fail"
    rationale = field(scenario, "rationale")
    assert isinstance(rationale, str)
    assert rationale.startswith("judge unavailable"), rationale