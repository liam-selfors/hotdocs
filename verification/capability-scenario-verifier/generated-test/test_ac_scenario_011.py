# hotdocs-criterion: sha256:8b128a2b4a727932a876d97b3086d88c863ab7ed8c1121ff41b5a3073f3da173
import json
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


class _SentinelBackend:
    def __init__(self, token):
        self.token = token

    def __call__(self, prompt, model, **params):
        raise AssertionError("sentinel backend must never be invoked by the fake")

    def __repr__(self):
        return "_SentinelBackend(" + repr(self.token) + ")"


FENCED_REPLY = (
    "Verdict:\n```json\n"
    + json.dumps({"result": "pass", "rationale": "ok"})
    + "\n```\nDone."
)
BARE_REPLY = json.dumps({"result": "pass", "rationale": "ok"})


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _plant_kind_python(repo_root):
    src = (
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n"
    )
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", src)


def _plant_fake_llm_endpoint(repo_root, log_path, reply_text, reply_error):
    src = (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "REPLY_TEXT = " + repr(reply_text) + "\n"
        "REPLY_ERROR = " + repr(reply_error) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    entry = {\n"
        "        'prompt': prompt,\n"
        "        'model': model,\n"
        "        'backend_token': getattr(backend, 'token', None),\n"
        "    }\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry) + '\\n')\n"
        "    if REPLY_ERROR is not None:\n"
        "        return {'text': None, 'model': model, 'backend': 'fake',\n"
        "                'model_call_error': dict(REPLY_ERROR)}\n"
        "    return {'text': REPLY_TEXT, 'model': model, 'backend': 'fake',\n"
        "            'model_call_error': None}\n"
    )
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", src)


def _plant_fake_test_author(repo_root, log_path):
    src = (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'criterion_id': bundle['criterion_id']}) + '\\n')\n"
        "    cid = bundle['criterion_id']\n"
        "    name = 'test_' + cid.lower().replace('-', '_') + '.py'\n"
        "    return {\n"
        "        'component_id': 'comp-foo',\n"
        "        'criterion_id': cid,\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': 'verification/capabilities/P-X/generated-test/' + name,\n"
        "                 'content': 'def test_x():\\n    assert True\\n'},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "test-author" / "test_author.py", src)


def _build_repo(repo_root, llm_log, author_log, reply_text, reply_error):
    _plant_kind_python(repo_root)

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
    _write(repo_root / "gen" / "foo" / "foo.py", "MARKER_SOURCE = 1\n")

    _write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# P-X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given a foo holding MARKER_GHERKIN\n"
        "When the foo runs\n"
        "Then the foo works\n"
        "```\n",
    )

    _plant_fake_llm_endpoint(repo_root, llm_log, reply_text, reply_error)
    _plant_fake_test_author(repo_root, author_log)


def _read_log(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _run(tmp_path, reply_text, reply_error):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    llm_log = logs / "complete.log"
    author_log = logs / "author.log"
    _build_repo(repo_root, llm_log, author_log, reply_text, reply_error)

    sentinel = _SentinelBackend("sentinel-token-ac-scenario-011")
    result = capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, "m", llm_backend=sentinel
    )
    report = field(result, "capability_scenario_report")
    assert report is not None
    cap = report["P-X"] if isinstance(report, dict) else getattr(report, "P-X")
    scenarios = field(cap, "scenarios")
    matching = [s for s in scenarios if field(s, "id") == "CS-X-001"]
    assert len(matching) == 1, scenarios
    return matching[0], _read_log(llm_log), sentinel


def test_fenced_reply_passes_and_complete_called_once(tmp_path):
    scenario, calls, sentinel = _run(tmp_path, FENCED_REPLY, None)

    assert len(calls) == 1, calls
    call = calls[0]
    assert call["model"] == "m"
    assert call["backend_token"] == sentinel.token
    assert "MARKER_SOURCE" in call["prompt"]
    assert "MARKER_GHERKIN" in call["prompt"]

    assert field(scenario, "result") == "pass"
    assert field(scenario, "rationale") == "ok"


def test_unfenced_reply_passes(tmp_path):
    scenario, calls, sentinel = _run(tmp_path, BARE_REPLY, None)

    assert len(calls) == 1, calls
    assert field(scenario, "result") == "pass"
    assert field(scenario, "rationale") == "ok"


@pytest.mark.parametrize(
    "reply_text, reply_error",
    [
        (None, {"category": "network", "message": "connection refused"}),
        ("not json", None),
        (json.dumps({"result": "maybe"}), None),
    ],
    ids=["model_call_error", "not_json", "result_maybe"],
)
def test_bad_reply_fails_judge_unavailable(tmp_path, reply_text, reply_error):
    scenario, calls, sentinel = _run(tmp_path, reply_text, reply_error)

    assert len(calls) == 1, calls
    assert field(scenario, "result") == "fail"
    rationale = field(scenario, "rationale")
    assert isinstance(rationale, str)
    assert rationale.startswith("judge unavailable"), rationale