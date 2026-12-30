# hotdocs-criterion: sha256:32ed4abc7a457aaf622631456ed33f7c3cce948e83d87a3295c5a8473326a0a1
import json
from pathlib import Path

import pytest

import generation_loop


BUNDLE = {
    "component_id": "comp-widget",
    "criterion_text": "CRIT",
    "requirement_text": "REQ",
    "interface": "IFACE",
}

FENCED_PASS = '```json\n{"result": "pass", "rationale": "ok"}\n```'


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _authoring_result():
    return {
        "component_id": "comp-widget",
        "criterion_id": "AC-WIDGET-001",
        "model": "m",
        "seed": 4,
        "prompt_version": "v1",
        "cache_hit": False,
        "file": {
            "path": "verification/widget/generated-test/test_ac_widget_001.py",
            "content": "def test_x():\n    assert True\n",
        },
        "model_call_error": None,
        "repair_attempts": 0,
        "probe_findings": [],
    }


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    author_log = logs / "author.jsonl"
    complete_log = logs / "complete.jsonl"
    reply_file = logs / "reply.json"

    _write(repo_root / "gen" / "widget" / "widget.py", "CODE-MARK = 1\n")
    pyc = repo_root / "gen" / "widget" / "__pycache__" / "x.pyc"
    pyc.parent.mkdir(parents=True, exist_ok=True)
    pyc.write_bytes(b"\x00\x01PYC\xff\xfe")

    author_src = (
        "import json\n"
        "LOG = " + repr(str(author_log)) + "\n"
        "RESULT = " + repr(_authoring_result()) + "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    record = {\n"
        "        'bundle': dict(bundle),\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'repo_root': None if repo_root is None else str(repo_root),\n"
        "        'llm_backend': repr(llm_backend),\n"
        "    }\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(record) + '\\n')\n"
        "    return dict(RESULT)\n"
    )
    _write(repo_root / "gen" / "test-author" / "test_author.py", author_src)

    endpoint_src = (
        "import json\n"
        "LOG = " + repr(str(complete_log)) + "\n"
        "REPLY = " + repr(str(reply_file)) + "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'prompt': prompt, 'model': model}) + '\\n')\n"
        "    with open(REPLY, 'r', encoding='utf-8') as f:\n"
        "        reply = json.load(f)\n"
        "    if reply.get('error'):\n"
        "        return {'text': None, 'model': model, 'backend': 'injected',\n"
        "                'model_call_error': {'category': 'network', 'message': 'm'}}\n"
        "    return {'text': reply['text'], 'model': model, 'backend': 'injected',\n"
        "            'model_call_error': None}\n"
    )
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", endpoint_src)

    return repo_root, author_log, complete_log, reply_file


def _set_reply(reply_file, text=None, error=False):
    reply_file.write_text(json.dumps({"text": text, "error": error}), encoding="utf-8")


def _lines(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_closures_call_author_and_judge_with_bundle_and_code(tmp_path):
    repo_root, author_log, complete_log, reply_file = _build_repo(tmp_path)
    _set_reply(reply_file, text=FENCED_PASS)

    closures = generation_loop.make_closures("m", 4, repo_root)
    test_author, judge = closures

    authored = test_author(dict(BUNDLE))
    assert authored == _authoring_result()

    author_calls = _lines(author_log)
    assert len(author_calls) == 1
    call = author_calls[0]
    assert call["bundle"] == BUNDLE
    assert call["model"] == "m"
    assert call["seed"] == 4
    assert Path(call["repo_root"]).resolve() == repo_root.resolve()

    verdict = judge(dict(BUNDLE))
    assert field(verdict, "result") == "pass"
    assert field(verdict, "rationale") == "ok"

    prompts = _lines(complete_log)
    assert len(prompts) == 1
    prompt = prompts[0]["prompt"]
    assert "CRIT" in prompt
    assert "REQ" in prompt
    assert "IFACE" in prompt
    assert "CODE-MARK = 1" in prompt


@pytest.mark.parametrize(
    "reply",
    [
        {"text": '{"result": "maybe", "rationale": "x"}', "error": False},
        {"text": "no json", "error": False},
        {"text": None, "error": True},
    ],
    ids=["unknown-result", "no-json", "model-call-error"],
)
def test_judge_unavailable_returns_fail(tmp_path, reply):
    repo_root, author_log, complete_log, reply_file = _build_repo(tmp_path)
    _set_reply(reply_file, text=reply["text"], error=reply["error"])

    test_author, judge = generation_loop.make_closures("m", 4, repo_root)

    verdict = judge(dict(BUNDLE))
    assert field(verdict, "result") == "fail"
    rationale = field(verdict, "rationale")
    assert isinstance(rationale, str)
    assert rationale.startswith("judge unavailable: ")

    assert len(_lines(complete_log)) == 1