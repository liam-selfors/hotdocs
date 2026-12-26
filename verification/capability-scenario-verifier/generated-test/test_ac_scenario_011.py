# hotdocs-criterion: sha256:91159bce260eac61558a595552358866efd22a9402ef0a0e2004ed10924ddcd7
import json
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


SENTINEL_TOKEN = "SENTINEL-BACKEND-7f3c2a91"


class _SentinelBackend:
    def __call__(self, prompt, model, **params):
        raise AssertionError("the sentinel backend must not be called by the fake")

    def __repr__(self):
        return SENTINEL_TOKEN


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_repo(tmp_path, response):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "complete.log"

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

    # Realizing component.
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
        "MARKER = " + repr("MARKER_SOURCE") + "\n"
        "\n"
        "\n"
        "def run():\n"
        "    return MARKER\n",
    )

    # Capability with one llm-judge scenario.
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
        "Given the text MARKER_GHERKIN\n"
        "When the judge reads the code\n"
        "Then it finds the marker\n"
        "```\n",
    )

    # Fake llm-endpoint.
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "import json\n"
        "\n"
        "RESPONSE = " + repr(response) + "\n"
        "LOG = " + repr(str(log)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'prompt': prompt, 'model': model, 'backend': repr(backend)}) + '\\n')\n"
        "    return {'text': RESPONSE['text'], 'model': model, 'backend': 'fake',\n"
        "            'model_call_error': RESPONSE['model_call_error']}\n",
    )

    # Fake test-author (should not be needed for an llm-judge scenario).
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {\n"
        "        'component_id': 'comp-foo',\n"
        "        'criterion_id': bundle['criterion_id'],\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': 'verification/capabilities/P-X/generated-test/test_cs_x_001.py',\n"
        "                 'content': 'def test_x():\\n    assert True\\n'},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )
    return repo_root, log


def _run(tmp_path, response):
    repo_root, log = _build_repo(tmp_path, response)
    sentinel = _SentinelBackend()
    result = capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, "m", llm_backend=sentinel
    )
    report = field(result, "capability_scenario_report")
    assert report is not None
    entry = field(report, "P-X")
    scenarios = list(field(entry, "scenarios"))
    matching = [s for s in scenarios if field(s, "id") == "CS-X-001"]
    assert len(matching) == 1, scenarios
    calls = []
    if log.exists():
        calls = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]
    return matching[0], calls


def _verdict_text(verdict):
    return json.dumps(verdict)


def test_fenced_reply_is_parsed_and_complete_called_once(tmp_path):
    text = (
        "Verdict:\n```json\n"
        + json.dumps({"result": "pass", "rationale": "ok"})
        + "\n```\nDone."
    )
    scenario, calls = _run(tmp_path, {"text": text, "model_call_error": None})

    assert len(calls) == 1, calls
    call = calls[0]
    assert call["model"] == "m"
    assert call["backend"] == SENTINEL_TOKEN
    assert "MARKER_SOURCE" in call["prompt"]
    assert "MARKER_GHERKIN" in call["prompt"]

    assert field(scenario, "result") == "pass"
    assert field(scenario, "rationale") == "ok"


def test_unfenced_reply_is_parsed(tmp_path):
    text = json.dumps({"result": "pass", "rationale": "ok"})
    scenario, calls = _run(tmp_path, {"text": text, "model_call_error": None})

    assert len(calls) == 1, calls
    assert field(scenario, "result") == "pass"
    assert field(scenario, "rationale") == "ok"


@pytest.mark.parametrize(
    "response",
    [
        {"text": None, "model_call_error": {"category": "network", "message": "network unreachable"}},
        {"text": "not json", "model_call_error": None},
        {"text": json.dumps({"result": "maybe"}), "model_call_error": None},
    ],
    ids=["model_call_error", "not_json", "result_maybe"],
)
def test_unusable_reply_fails_as_judge_unavailable(tmp_path, response):
    scenario, calls = _run(tmp_path, response)

    assert len(calls) == 1, calls
    assert field(scenario, "result") == "fail"
    rationale = field(scenario, "rationale")
    assert isinstance(rationale, str)
    assert rationale.startswith("judge unavailable"), rationale