# hotdocs-criterion: sha256:c7d53cd61ff5252a868be47929625ee6de61f7760345873a5edb878724c57ccb
import json
from pathlib import Path

import pytest

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


class _SentinelBackend:
    def __call__(self, prompt, model, **params):
        raise AssertionError("sentinel backend must never be invoked by the fake")

    def __repr__(self):
        return "SENTINEL_BACKEND_AC_SCENARIO_011"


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
    path.write_text(text)


def _fake_llm_endpoint_source(log_path, reply):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "REPLY = " + repr(reply) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write(json.dumps({'prompt': prompt, 'model': model,\n"
        "                             'backend_id': id(backend),\n"
        "                             'backend_repr': repr(backend)}) + '\\n')\n"
        "    out = dict(REPLY)\n"
        "    out['model'] = model\n"
        "    return out\n"
    )


def _build_repo(repo_root, reply):
    # Planted python adapter (test spec).
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SOURCE)

    # Realizing component comp-foo with its code under gen/foo/.
    _write(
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
        "# Foo\n"
        "\n"
        "A component realizing P-X.\n",
    )
    _write(
        repo_root / "gen" / "foo" / "foo.py",
        "MARKER_SOURCE = " + repr("MARKER_SOURCE") + "\n"
        "\n"
        "\n"
        "def foo():\n"
        "    return MARKER_SOURCE\n",
    )

    # Capability P-X with one llm-judge scenario.
    _write(
        repo_root / "specs" / "product" / "x.md",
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
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given a foo holding MARKER_GHERKIN\n"
        "When foo is called\n"
        "Then it returns the marker\n"
        "```\n",
    )

    log_path = repo_root.parent / (repo_root.name + "-complete-log.jsonl")
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        _fake_llm_endpoint_source(log_path, reply),
    )
    return log_path


def _text_reply(text):
    return {"text": text, "model": "m", "backend": "fake", "model_call_error": None}


def _error_reply():
    return {
        "text": None,
        "model": "m",
        "backend": "fake",
        "model_call_error": {"category": "network", "message": "connection refused"},
    }


def _scenario(result, scenario_id="CS-X-001"):
    report = field(result, "capability_scenario_report")
    assert report is not None
    entry = report["P-X"] if isinstance(report, dict) else getattr(report, "P-X")
    scenarios = field(entry, "scenarios")
    matches = [s for s in scenarios if field(s, "id") == scenario_id]
    assert len(matches) == 1, scenarios
    return matches[0]


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def test_fenced_reply_single_call_with_model_backend_and_markers(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    text = (
        "Verdict:\n```json\n"
        + json.dumps({"result": "pass", "rationale": "ok"})
        + "\n```\nDone."
    )
    log_path = _build_repo(repo_root, _text_reply(text))
    sentinel = _SentinelBackend()

    result = capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, "m", llm_backend=sentinel
    )

    calls = _read_log(log_path)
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


def test_unfenced_json_reply_passes(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    text = json.dumps({"result": "pass", "rationale": "ok"})
    _build_repo(repo_root, _text_reply(text))

    result = capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, "m", llm_backend=_SentinelBackend()
    )

    scenario = _scenario(result)
    assert field(scenario, "result") == "pass"
    assert field(scenario, "rationale") == "ok"


@pytest.mark.parametrize(
    "reply",
    [
        _error_reply(),
        _text_reply("not json"),
        _text_reply(json.dumps({"result": "maybe"})),
    ],
    ids=["model_call_error", "not_json", "result_maybe"],
)
def test_unusable_reply_fails_as_judge_unavailable(tmp_path, reply):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(repo_root, reply)

    result = capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, "m", llm_backend=_SentinelBackend()
    )

    scenario = _scenario(result)
    assert field(scenario, "result") == "fail"
    rationale = field(scenario, "rationale")
    assert isinstance(rationale, str)
    assert rationale.startswith("judge unavailable"), rationale