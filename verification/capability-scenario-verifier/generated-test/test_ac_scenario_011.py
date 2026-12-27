# hotdocs-criterion: sha256:57196ef8a1b29e11cfa3c3f836360f400ee132be54c3d9e2deecf58739940d9f
import json
from pathlib import Path

import pytest

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


class _Sentinel:
    tag = "SENTINEL-BACKEND-AC-SCENARIO-011"

    def __call__(self, prompt, model, **params):
        raise AssertionError("the sentinel backend must never be invoked by the fake")


KIND_PYTHON_SOURCE = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_repo(repo_root, mode):
    # The planted python adapter.
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SOURCE)

    # The realizing component foo.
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
        "# Foo\n"
        "\n"
        "A component realizing P-X.\n",
    )
    _write(
        repo_root / "gen" / "foo" / "foo.py",
        "# MARKER_SOURCE\n"
        "def foo():\n"
        "    return " + repr("MARKER_SOURCE") + "\n",
    )

    # The capability P-X with one llm-judge scenario.
    _write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given a foo holding MARKER_GHERKIN\n"
        "When it is judged\n"
        "Then it is judged sound\n"
        "```\n",
    )

    # Fake llm-endpoint: logs each call, replies as the mode file says.
    log_path = repo_root / "complete_calls.log"
    mode_path = repo_root / "complete_mode.json"
    mode_path.write_text(json.dumps(mode), encoding="utf-8")
    endpoint_source = (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "MODE = " + repr(str(mode_path)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    record = {\n"
        "        \"prompt\": prompt,\n"
        "        \"model\": model,\n"
        "        \"backend_id\": id(backend),\n"
        "        \"backend_tag\": getattr(backend, \"tag\", None),\n"
        "    }\n"
        "    with open(LOG, \"a\", encoding=\"utf-8\") as f:\n"
        "        f.write(json.dumps(record) + \"\\n\")\n"
        "    with open(MODE, encoding=\"utf-8\") as f:\n"
        "        mode = json.load(f)\n"
        "    if mode[\"kind\"] == \"error\":\n"
        "        return {\"text\": None, \"model\": model, \"backend\": \"fake\",\n"
        "                \"model_call_error\": {\"category\": \"network\", \"message\": \"network down\"}}\n"
        "    return {\"text\": mode[\"text\"], \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n"
    )
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", endpoint_source)

    # Fake test-author (no generated-test scenario here; supplied as the fixtures say).
    author_source = (
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {\n"
        "        \"component_id\": \"comp-foo\",\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": \"verification/capabilities/P-X/generated-test/test_cs_x_001.py\",\n"
        "                 \"content\": \"def test_x():\\n    assert True\\n\"},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "test-author" / "test_author.py", author_source)

    return log_path


def _read_calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _scenario(result):
    report = field(result, "capability_scenario_report")
    entry = report["P-X"] if isinstance(report, dict) else getattr(report, "P-X")
    scenarios = field(entry, "scenarios")
    matches = [s for s in scenarios if field(s, "id") == "CS-X-001"]
    assert len(matches) == 1, scenarios
    return matches[0]


def _run(tmp_path, mode):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = _build_repo(repo_root, mode)
    sentinel = _Sentinel()
    result = capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, "m", llm_backend=sentinel
    )
    return result, _read_calls(log_path), sentinel


def test_fenced_reply_is_parsed_and_call_is_made_once(tmp_path):
    text = (
        "Verdict:\n```json\n"
        + json.dumps({"result": "pass", "rationale": "ok"})
        + "\n```\nDone."
    )
    result, calls, sentinel = _run(tmp_path, {"kind": "text", "text": text})

    assert len(calls) == 1, calls
    call = calls[0]
    assert call["model"] == "m"
    assert call["backend_id"] == id(sentinel)
    assert call["backend_tag"] == _Sentinel.tag
    assert "MARKER_SOURCE" in call["prompt"]
    assert "MARKER_GHERKIN" in call["prompt"]

    scenario = _scenario(result)
    assert field(scenario, "result") == "pass"
    assert field(scenario, "rationale") == "ok"


def test_unfenced_reply_is_parsed(tmp_path):
    text = json.dumps({"result": "pass", "rationale": "ok"})
    result, calls, _ = _run(tmp_path, {"kind": "text", "text": text})

    assert len(calls) == 1, calls
    scenario = _scenario(result)
    assert field(scenario, "result") == "pass"
    assert field(scenario, "rationale") == "ok"


@pytest.mark.parametrize(
    "mode",
    [
        {"kind": "error"},
        {"kind": "text", "text": "not json"},
        {"kind": "text", "text": json.dumps({"result": "maybe"})},
    ],
    ids=["model_call_error", "not_json", "result_maybe"],
)
def test_unusable_reply_fails_as_judge_unavailable(tmp_path, mode):
    result, calls, _ = _run(tmp_path, mode)

    assert len(calls) == 1, calls
    scenario = _scenario(result)
    assert field(scenario, "result") == "fail"
    rationale = field(scenario, "rationale")
    assert isinstance(rationale, str)
    assert rationale.startswith("judge unavailable"), rationale