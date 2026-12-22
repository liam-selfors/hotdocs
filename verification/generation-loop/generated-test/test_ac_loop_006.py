# hotdocs-criterion: sha256:47a60c74602bae9def7d9fa8ad41046cc100d13c834b4a15171aba2b10568b73
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BUNDLE = {
    "component_id": "comp-widget",
    "criterion_text": "CRIT",
    "requirement_text": "REQ",
    "interface": "IFACE",
}


def _author_source(log_path):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'bundle': dict(bundle), 'model': model, 'seed': seed,\n"
        "                            'repo_root': None if repo_root is None else str(repo_root)}) + '\\n')\n"
        "    return {\n"
        "        'component_id': bundle['component_id'],\n"
        "        'criterion_id': 'AC-WIDGET-001',\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': 'verification/widget/generated-test/test_ac_widget_001.py',\n"
        "                 'content': 'x = 1\\n'},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )


def _endpoint_source(log_path, reply_path):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "REPLY = " + repr(str(reply_path)) + "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'prompt': prompt, 'model': model}) + '\\n')\n"
        "    with open(REPLY, encoding='utf-8') as f:\n"
        "        reply = json.load(f)\n"
        "    if reply.get('error'):\n"
        "        return {'text': None, 'model': model, 'backend': 'stand-in',\n"
        "                'model_call_error': {'category': 'network', 'message': 'backend down'}}\n"
        "    return {'text': reply['text'], 'model': model, 'backend': 'stand-in',\n"
        "            'model_call_error': None}\n"
    )


def _setup(tmp_path):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir()
    widget = repo_root / "gen" / "widget"
    (widget / "__pycache__").mkdir(parents=True)
    (widget / "widget.py").write_text("CODE-MARK = 1\n", encoding="utf-8")
    (widget / "__pycache__" / "x.pyc").write_bytes(b"\x00\x01PYC-MARK\x02")

    author_log = logs / "author.log"
    endpoint_log = logs / "endpoint.log"
    reply_path = logs / "reply.json"

    author_dir = repo_root / "gen" / "test-author"
    author_dir.mkdir(parents=True)
    (author_dir / "test_author.py").write_text(_author_source(author_log), encoding="utf-8")

    endpoint_dir = repo_root / "gen" / "llm-endpoint"
    endpoint_dir.mkdir(parents=True)
    (endpoint_dir / "llm_endpoint.py").write_text(
        _endpoint_source(endpoint_log, reply_path), encoding="utf-8"
    )
    return repo_root, author_log, endpoint_log, reply_path


def _set_reply(reply_path, text=None, error=False):
    reply_path.write_text(json.dumps({"text": text, "error": error}), encoding="utf-8")


def _read_lines(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_closures_call_author_and_judge(tmp_path):
    repo_root, author_log, endpoint_log, reply_path = _setup(tmp_path)
    _set_reply(reply_path, text="```json\n" + '{"result": "pass", "rationale": "ok"}' + "\n```")

    closures = generation_loop.make_closures("m", 4, repo_root)
    assert len(closures) == 2
    test_author, judge = closures

    authored = test_author(dict(BUNDLE))
    author_calls = _read_lines(author_log)
    assert len(author_calls) == 1
    assert author_calls[0]["bundle"] == BUNDLE
    assert author_calls[0]["model"] == "m"
    assert author_calls[0]["seed"] == 4
    assert field(authored, "criterion_id") == "AC-WIDGET-001"
    assert field(authored, "seed") == 4

    verdict = judge(dict(BUNDLE))
    assert field(verdict, "result") == "pass"
    assert field(verdict, "rationale") == "ok"
    if isinstance(verdict, dict):
        assert verdict == {"result": "pass", "rationale": "ok"}

    endpoint_calls = _read_lines(endpoint_log)
    assert len(endpoint_calls) == 1
    prompt = endpoint_calls[0]["prompt"]
    assert "CRIT" in prompt
    assert "REQ" in prompt
    assert "IFACE" in prompt
    assert "CODE-MARK = 1" in prompt


def test_judge_unavailable_replies_fail(tmp_path):
    repo_root, author_log, endpoint_log, reply_path = _setup(tmp_path)
    _, judge = generation_loop.make_closures("m", 4, repo_root)

    cases = [
        {"text": "```json\n" + '{"result": "maybe", "rationale": "x"}' + "\n```", "error": False},
        {"text": "no json", "error": False},
        {"text": None, "error": True},
    ]
    for i, case in enumerate(cases, start=1):
        _set_reply(reply_path, text=case["text"], error=case["error"])
        verdict = judge(dict(BUNDLE))
        assert field(verdict, "result") == "fail", case
        rationale = field(verdict, "rationale")
        assert isinstance(rationale, str), case
        assert rationale.startswith("judge unavailable: "), (case, rationale)
        assert len(_read_lines(endpoint_log)) == i