# hotdocs-criterion: sha256:38e6d4759a6851b40970f18f59acc3e42f621f3a56afb59a77dcde2f106641f8
import json
from pathlib import Path

import pytest

import generation_loop


FENCED_PASS = "```json\n{\"result\": \"pass\", \"rationale\": \"ok\"}\n```"

BUNDLE = {
    "component_id": "comp-widget",
    "criterion_text": "CRIT",
    "requirement_text": "REQ",
    "interface": "IFACE",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write_test_author_fake(repo_root, log_path):
    src = (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "GATE_VERSION = 'generated_test@3.0.0'\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    record = {\n"
        "        'bundle': dict(bundle),\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'repo_root': str(repo_root),\n"
        "        'llm_backend': repr(llm_backend),\n"
        "    }\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(record) + '\\n')\n"
        "    return {\n"
        "        'component_id': bundle['component_id'],\n"
        "        'criterion_id': 'AC-WIDGET-001',\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': 'verification/widget/generated-test/test_ac_widget_001.py',\n"
        "                 'content': '# test\\n'},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )
    d = repo_root / "gen" / "test-author"
    d.mkdir(parents=True, exist_ok=True)
    (d / "test_author.py").write_text(src, encoding="utf-8")


def write_llm_endpoint_fake(repo_root, log_path, reply_path):
    src = (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "REPLY = " + repr(str(reply_path)) + "\n"
        "DEFAULT_TIMEOUT_SECONDS = 600\n"
        "\n"
        "class ModelResolutionError(Exception):\n"
        "    pass\n"
        "\n"
        "def parse_model(model):\n"
        "    return (None, model)\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'prompt': prompt, 'model': model}) + '\\n')\n"
        "    with open(REPLY, encoding='utf-8') as f:\n"
        "        reply = json.load(f)\n"
        "    if reply.get('error') is not None:\n"
        "        return {'text': None, 'model': model, 'backend': 'mock',\n"
        "                'model_call_error': reply['error']}\n"
        "    return {'text': reply['text'], 'model': model, 'backend': 'mock',\n"
        "            'model_call_error': None}\n"
    )
    d = repo_root / "gen" / "llm-endpoint"
    d.mkdir(parents=True, exist_ok=True)
    (d / "llm_endpoint.py").write_text(src, encoding="utf-8")


def set_reply(reply_path, text=None, error=None):
    reply_path.write_text(json.dumps({"text": text, "error": error}), encoding="utf-8")


def read_log(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


@pytest.fixture
def env(tmp_path):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir()
    widget = repo_root / "gen" / "widget"
    widget.mkdir(parents=True)
    (widget / "widget.py").write_text("CODE-MARK = 1\n", encoding="utf-8")
    pyc = widget / "__pycache__"
    pyc.mkdir()
    (pyc / "x.pyc").write_bytes(b"\x00\xff\xfe\x00PYC")

    author_log = logs / "author.jsonl"
    llm_log = logs / "llm.jsonl"
    reply_path = logs / "reply.json"
    write_test_author_fake(repo_root, author_log)
    write_llm_endpoint_fake(repo_root, llm_log, reply_path)
    return {
        "repo_root": repo_root,
        "author_log": author_log,
        "llm_log": llm_log,
        "reply_path": reply_path,
    }


def test_closures_call_author_test_and_judge_with_prompt(env):
    repo_root = env["repo_root"]
    set_reply(env["reply_path"], text=FENCED_PASS)

    closures = generation_loop.make_closures("m", 4, repo_root)
    test_author, judge = closures

    author_result = test_author(dict(BUNDLE))
    calls = read_log(env["author_log"])
    assert len(calls) == 1
    call = calls[0]
    assert call["bundle"] == BUNDLE
    assert call["model"] == "m"
    assert call["seed"] == 4
    assert field(author_result, "criterion_id") == "AC-WIDGET-001"

    verdict = judge(dict(BUNDLE))
    assert field(verdict, "result") == "pass"
    assert field(verdict, "rationale") == "ok"

    prompts = read_log(env["llm_log"])
    assert len(prompts) == 1
    prompt = prompts[0]["prompt"]
    assert "CRIT" in prompt
    assert "REQ" in prompt
    assert "IFACE" in prompt
    assert "CODE-MARK = 1" in prompt


@pytest.mark.parametrize(
    "reply",
    [
        {"text": json.dumps({"result": "maybe", "rationale": "x"}), "error": None},
        {"text": "no json", "error": None},
        {"text": None, "error": {"category": "network", "message": "backend down"}},
    ],
    ids=["bad-result", "unparseable", "model-call-error"],
)
def test_judge_unavailable_returns_fail(env, reply):
    repo_root = env["repo_root"]
    set_reply(env["reply_path"], text=reply["text"], error=reply["error"])

    _test_author, judge = generation_loop.make_closures("m", 4, repo_root)
    verdict = judge(dict(BUNDLE))

    assert field(verdict, "result") == "fail"
    rationale = field(verdict, "rationale")
    assert isinstance(rationale, str)
    assert rationale.startswith("judge unavailable: ")
    assert len(read_log(env["llm_log"])) == 1