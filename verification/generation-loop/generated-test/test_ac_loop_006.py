# hotdocs-criterion: sha256:ff5dd600d544419a1d62e9b6a84800394eced69cd7c5d31f441926248404c385
import json
from pathlib import Path

import pytest

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BUNDLE = {
    "component_id": "comp-widget",
    "criterion_text": "CRIT",
    "requirement_text": "REQ",
    "interface": "IFACE",
}


TEST_AUTHOR_BODY = (
    "import json\n"
    "\n"
    "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
    "    rec = {\n"
    "        'bundle': dict(bundle),\n"
    "        'model': model,\n"
    "        'seed': seed,\n"
    "        'repo_root': None if repo_root is None else str(repo_root),\n"
    "        'llm_backend_is_none': llm_backend is None,\n"
    "    }\n"
    "    with open(LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps(rec) + '\\n')\n"
    "    return {\n"
    "        'component_id': bundle['component_id'],\n"
    "        'criterion_id': 'AC-WIDGET-001',\n"
    "        'model': model,\n"
    "        'seed': seed,\n"
    "        'prompt_version': 'v1',\n"
    "        'cache_hit': False,\n"
    "        'file': {'path': 'verification/widget/generated-test/test_ac_widget_001.py',\n"
    "                 'content': 'TEST-CONTENT'},\n"
    "        'model_call_error': None,\n"
    "        'repair_attempts': 0,\n"
    "        'probe_findings': [],\n"
    "    }\n"
)


LLM_ENDPOINT_BODY = (
    "import json\n"
    "\n"
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    with open(LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps({'prompt': prompt, 'model': model}) + '\\n')\n"
    "    with open(CTL, encoding='utf-8') as f:\n"
    "        ctl = json.load(f)\n"
    "    if ctl.get('error') is not None:\n"
    "        return {'text': None, 'model': model, 'backend': 'mock',\n"
    "                'model_call_error': ctl['error']}\n"
    "    return {'text': ctl['text'], 'model': model, 'backend': 'mock',\n"
    "            'model_call_error': None}\n"
    "\n"
    "def parse_model(model):\n"
    "    return (None, model)\n"
)


def build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    widget = repo_root / "gen" / "widget"
    (widget / "__pycache__").mkdir(parents=True)
    (widget / "widget.py").write_text("CODE-MARK = 1\n", encoding="utf-8")
    (widget / "__pycache__" / "x.pyc").write_bytes(b"\x00\x01\x02PYC-BYTES\xff")

    author_log = tmp_path / "author_log.jsonl"
    llm_log = tmp_path / "llm_log.jsonl"
    ctl = tmp_path / "llm_ctl.json"

    ta_dir = repo_root / "gen" / "test-author"
    ta_dir.mkdir(parents=True)
    (ta_dir / "test_author.py").write_text(
        "LOG = " + repr(str(author_log)) + "\n" + TEST_AUTHOR_BODY, encoding="utf-8"
    )

    le_dir = repo_root / "gen" / "llm-endpoint"
    le_dir.mkdir(parents=True)
    (le_dir / "llm_endpoint.py").write_text(
        "LOG = " + repr(str(llm_log)) + "\n"
        + "CTL = " + repr(str(ctl)) + "\n"
        + LLM_ENDPOINT_BODY,
        encoding="utf-8",
    )
    return repo_root, author_log, llm_log, ctl


def set_reply(ctl, text=None, error=None):
    ctl.write_text(json.dumps({"text": text, "error": error}), encoding="utf-8")


def read_log(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_closures_call_author_test_and_judge_with_prompt(tmp_path):
    repo_root, author_log, llm_log, ctl = build_repo(tmp_path)
    set_reply(ctl, text="```json\n{\"result\": \"pass\", \"rationale\": \"ok\"}\n```")

    closures = generation_loop.make_closures("m", 4, repo_root)
    assert isinstance(closures, tuple)
    test_author, judge = closures

    authored = test_author(dict(BUNDLE))
    calls = read_log(author_log)
    assert len(calls) == 1
    call = calls[0]
    assert call["bundle"] == BUNDLE
    assert call["model"] == "m"
    assert call["seed"] == 4
    assert call["repo_root"] is not None
    assert Path(call["repo_root"]).resolve() == repo_root.resolve()
    assert field(authored, "criterion_id") == "AC-WIDGET-001"
    assert field(authored, "file")["content"] == "TEST-CONTENT"

    verdict = judge(dict(BUNDLE))
    assert field(verdict, "result") == "pass"
    assert field(verdict, "rationale") == "ok"

    prompts = read_log(llm_log)
    assert len(prompts) == 1
    prompt = prompts[0]["prompt"]
    assert prompts[0]["model"] == "m"
    assert "CRIT" in prompt
    assert "REQ" in prompt
    assert "IFACE" in prompt
    assert "CODE-MARK = 1" in prompt


@pytest.mark.parametrize(
    "text,error",
    [
        (json.dumps({"result": "maybe", "rationale": "x"}), None),
        ("no json", None),
        (None, {"category": "rate_limit", "message": "429 from backend"}),
    ],
    ids=["bad-result", "unparseable", "model-call-error"],
)
def test_judge_unavailable_returns_fail(tmp_path, text, error):
    repo_root, author_log, llm_log, ctl = build_repo(tmp_path)
    set_reply(ctl, text=text, error=error)

    test_author, judge = generation_loop.make_closures("m", 4, repo_root)
    verdict = judge(dict(BUNDLE))

    assert field(verdict, "result") == "fail"
    rationale = field(verdict, "rationale")
    assert isinstance(rationale, str)
    assert rationale.startswith("judge unavailable: ")