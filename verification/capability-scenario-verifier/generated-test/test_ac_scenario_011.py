# hotdocs-criterion: sha256:8c25f0180dd9fa0817b3db3115c053249222e96592685289c78042a8585291f2
import json
from pathlib import Path

import pytest

import capability_scenario_verifier


MARKER_SOURCE = "MARKER_SOURCE"
MARKER_GHERKIN = "MARKER_GHERKIN"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


class _SentinelBackend:
    def __repr__(self):
        return "<sentinel-backend-ac-scenario-011>"

    def __call__(self, prompt, model, **params):
        raise AssertionError("the sentinel backend must never be invoked by the fake complete")


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _plant_kind_python(repo_root):
    source = (
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n"
    )
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", source)


def _plant_component(repo_root):
    component_md = (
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
        "A fixture component realizing P-X.\n"
    )
    _write(repo_root / "specs" / "components" / "foo" / "component.md", component_md)
    _write(
        repo_root / "gen" / "foo" / "foo.py",
        "# " + MARKER_SOURCE + "\n"
        "VALUE = " + repr(MARKER_SOURCE) + "\n",
    )


def _plant_capability(repo_root):
    fence = "`" * 3
    product_md = (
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
        + fence + "gherkin\n"
        "Given the value " + MARKER_GHERKIN + " is present\n"
        "When the capability runs\n"
        "Then it behaves as described\n"
        + fence + "\n"
    )
    _write(repo_root / "specs" / "product" / "x.md", product_md)


def _plant_llm_endpoint(repo_root, log_path, mode, payload):
    source = (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "MODE = " + repr(mode) + "\n"
        "PAYLOAD = " + repr(payload) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    record = {\"prompt\": prompt, \"model\": model,\n"
        "              \"backend_id\": id(backend), \"backend_repr\": repr(backend)}\n"
        "    with open(LOG, \"a\", encoding=\"utf-8\") as fh:\n"
        "        fh.write(json.dumps(record) + chr(10))\n"
        "    if MODE == \"error\":\n"
        "        return {\"text\": None, \"model\": model, \"backend\": \"fake\",\n"
        "                \"model_call_error\": {\"category\": \"network\", \"message\": PAYLOAD}}\n"
        "    return {\"text\": PAYLOAD, \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n"
    )
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", source)


def _build_repo(tmp_path, mode, payload):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "complete_calls.log"
    _plant_kind_python(repo_root)
    _plant_component(repo_root)
    _plant_capability(repo_root)
    _plant_llm_endpoint(repo_root, log_path, mode, payload)
    return repo_root, log_path


def _read_calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _scenario(result):
    report = field(result, "capability_scenario_report")
    assert report is not None
    entry = report["P-X"] if isinstance(report, dict) else getattr(report, "P-X")
    scenarios = field(entry, "scenarios")
    matching = [s for s in scenarios if field(s, "id") == "CS-X-001"]
    assert len(matching) == 1, scenarios
    return matching[0]


def test_fenced_reply_single_call_with_model_backend_and_markers(tmp_path):
    reply = (
        "Verdict:\n```json\n"
        + json.dumps({"result": "pass", "rationale": "ok"})
        + "\n```\nDone."
    )
    repo_root, log_path = _build_repo(tmp_path, "text", reply)
    sentinel = _SentinelBackend()

    result = capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, "m", llm_backend=sentinel
    )

    calls = _read_calls(log_path)
    assert len(calls) == 1, calls
    call = calls[0]
    assert call["model"] == "m"
    assert call["backend_id"] == id(sentinel)
    assert call["backend_repr"] == repr(sentinel)
    assert MARKER_SOURCE in call["prompt"]
    assert MARKER_GHERKIN in call["prompt"]

    scenario = _scenario(result)
    assert field(scenario, "result") == "pass"
    assert field(scenario, "rationale") == "ok"


def test_unfenced_reply_parses(tmp_path):
    reply = json.dumps({"result": "pass", "rationale": "ok"})
    repo_root, log_path = _build_repo(tmp_path, "text", reply)
    sentinel = _SentinelBackend()

    result = capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, "m", llm_backend=sentinel
    )

    assert len(_read_calls(log_path)) == 1
    scenario = _scenario(result)
    assert field(scenario, "result") == "pass"
    assert field(scenario, "rationale") == "ok"


@pytest.mark.parametrize(
    "mode, payload",
    [
        ("error", "backend unreachable"),
        ("text", "not json"),
        ("text", json.dumps({"result": "maybe"})),
    ],
    ids=["model_call_error", "not_json", "result_maybe"],
)
def test_unusable_reply_is_fail_judge_unavailable(tmp_path, mode, payload):
    repo_root, log_path = _build_repo(tmp_path, mode, payload)
    sentinel = _SentinelBackend()

    result = capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, "m", llm_backend=sentinel
    )

    assert len(_read_calls(log_path)) == 1
    scenario = _scenario(result)
    assert field(scenario, "result") == "fail"
    rationale = field(scenario, "rationale")
    assert isinstance(rationale, str)
    assert rationale.startswith("judge unavailable"), rationale