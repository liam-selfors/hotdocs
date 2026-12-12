# hotdocs-criterion: sha256:3551aea0156b645949e754751144b1849b56a7c3d6c9c9381c51998dfb2981ea
import json
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


class _BackendSentinel:
    def __repr__(self):
        return "<llm-backend-sentinel-ac-scenario-011>"

    def __call__(self, prompt, model, **params):
        raise AssertionError("the sentinel backend must never be invoked by the fake")


SENTINEL_REPR = "<llm-backend-sentinel-ac-scenario-011>"

FENCE = "```"


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _build_repo(repo_root, log_path, reply_text, error):
    # Planted python adapter so nothing depends on the tool's own.
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # The realizing component.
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
        "A fixture component.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n"
        "\n"
        "**R-FOO-001** — foo MUST exist.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: llm-judge\n"
        "\n"
        + FENCE + "gherkin\n"
        "Given foo\n"
        "When it is read\n"
        "Then it exists\n"
        + FENCE + "\n",
    )
    _write(
        repo_root / "gen" / "foo" / "foo.py",
        "# MARKER_SOURCE\n"
        "def foo():\n"
        "    return \"MARKER_SOURCE\"\n",
    )

    # The capability with one llm-judge scenario.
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
        + FENCE + "gherkin\n"
        "Given a widget MARKER_GHERKIN\n"
        "When it runs\n"
        "Then it works\n"
        + FENCE + "\n",
    )

    # Fake llm-endpoint that logs each call to a file the test controls.
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "REPLY = " + repr(reply_text) + "\n"
        "ERROR = " + repr(bool(error)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, \"a\") as f:\n"
        "        f.write(json.dumps({\"prompt\": prompt, \"model\": model, \"backend\": repr(backend)}) + \"\\n\")\n"
        "    if ERROR:\n"
        "        return {\"text\": None, \"model\": model, \"backend\": \"fake\",\n"
        "                \"model_call_error\": {\"category\": \"network\", \"message\": \"connection refused\"}}\n"
        "    return {\"text\": REPLY, \"model\": model, \"backend\": \"fake\", \"model_call_error\": None}\n",
    )


def _read_calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def _scenario(result):
    report = field(result, "capability_scenario_report")
    assert report is not None
    entry = field(report, "P-X") if not isinstance(report, dict) else report["P-X"]
    scenarios = field(entry, "scenarios")
    matches = [s for s in scenarios if field(s, "id") == "CS-X-001"]
    assert len(matches) == 1, scenarios
    return matches[0]


def _run(tmp_path, reply_text, error=False):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "complete_calls.log"
    _build_repo(repo_root, log_path, reply_text, error)
    sentinel = _BackendSentinel()
    result = capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, "m", llm_backend=sentinel
    )
    return result, _read_calls(log_path)


def test_fenced_reply_with_surrounding_prose_is_parsed(tmp_path):
    reply = (
        "Verdict:\n" + FENCE + "json\n"
        + json.dumps({"result": "pass", "rationale": "ok"})
        + "\n" + FENCE + "\nDone."
    )
    result, calls = _run(tmp_path, reply)

    assert len(calls) == 1, calls
    call = calls[0]
    assert call["model"] == "m"
    assert call["backend"] == SENTINEL_REPR
    assert "MARKER_SOURCE" in call["prompt"]
    assert "MARKER_GHERKIN" in call["prompt"]

    scenario = _scenario(result)
    assert field(scenario, "result") == "pass"
    assert field(scenario, "rationale") == "ok"


def test_unfenced_json_reply_is_parsed(tmp_path):
    reply = json.dumps({"result": "pass", "rationale": "ok"})
    result, calls = _run(tmp_path, reply)

    assert len(calls) == 1, calls
    scenario = _scenario(result)
    assert field(scenario, "result") == "pass"
    assert field(scenario, "rationale") == "ok"


@pytest.mark.parametrize(
    "reply_text,error",
    [
        (None, True),
        ("not json", False),
        (json.dumps({"result": "maybe"}), False),
    ],
    ids=["model_call_error", "not_json", "result_maybe"],
)
def test_unusable_reply_fails_as_judge_unavailable(tmp_path, reply_text, error):
    result, calls = _run(tmp_path, reply_text, error=error)

    assert len(calls) == 1, calls
    scenario = _scenario(result)
    assert field(scenario, "result") == "fail"
    rationale = field(scenario, "rationale")
    assert isinstance(rationale, str)
    assert rationale.startswith("judge unavailable"), rationale