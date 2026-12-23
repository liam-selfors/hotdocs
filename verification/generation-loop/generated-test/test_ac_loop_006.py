# hotdocs-criterion: sha256:a8109125ec40bb8407d12cb0fedb9e981741eddc4fcbdd4757f60d070745c9cc
import json
from pathlib import Path

import generation_loop


BUNDLE = {
    "component_id": "comp-widget",
    "criterion_text": "CRIT",
    "requirement_text": "REQ",
    "interface": "IFACE",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def read_log(path):
    path = Path(path)
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_reply(reply_path, text=None, error=None):
    Path(reply_path).write_text(json.dumps({"text": text, "error": error}), encoding="utf-8")


def build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir()
    author_log = logs / "author.jsonl"
    complete_log = logs / "complete.jsonl"
    reply_path = logs / "reply.json"

    widget = repo_root / "gen" / "widget"
    widget.mkdir(parents=True)
    (widget / "widget.py").write_text("CODE-MARK = 1\n", encoding="utf-8")
    pycache = widget / "__pycache__"
    pycache.mkdir()
    (pycache / "x.pyc").write_bytes(b"\x00\x01PYC-BYTES\x02")

    author_dir = repo_root / "gen" / "test-author"
    author_dir.mkdir(parents=True)
    author_src = (
        "import json\n"
        "LOG = " + repr(str(author_log)) + "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    record = {'bundle': dict(bundle), 'model': model, 'seed': seed,\n"
        "              'repo_root': str(repo_root), 'llm_backend': repr(llm_backend)}\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(record) + '\\n')\n"
        "    return {\n"
        "        'component_id': bundle.get('component_id'),\n"
        "        'criterion_id': bundle.get('criterion_id'),\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': 'verification/widget/generated-test/test_x.py', 'content': 'AUTHORED'},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )
    (author_dir / "test_author.py").write_text(author_src, encoding="utf-8")

    endpoint_dir = repo_root / "gen" / "llm-endpoint"
    endpoint_dir.mkdir(parents=True)
    endpoint_src = (
        "import json\n"
        "LOG = " + repr(str(complete_log)) + "\n"
        "REPLY = " + repr(str(reply_path)) + "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'prompt': prompt, 'model': model}) + '\\n')\n"
        "    with open(REPLY, encoding='utf-8') as f:\n"
        "        r = json.load(f)\n"
        "    if r.get('error') is not None:\n"
        "        return {'text': None, 'model': model, 'backend': 'mock', 'model_call_error': r['error']}\n"
        "    return {'text': r['text'], 'model': model, 'backend': 'mock', 'model_call_error': None}\n"
        "def parse_model(model):\n"
        "    return (None, model)\n"
        "def resolve_provider(model, config=None):\n"
        "    return {'provider': None, 'model': model, 'base_url': None, 'api_key_env': None,\n"
        "            'timeout_seconds': 600, 'auth': None}\n"
        "DEFAULT_TIMEOUT_SECONDS = 600\n"
    )
    (endpoint_dir / "llm_endpoint.py").write_text(endpoint_src, encoding="utf-8")

    return repo_root, author_log, complete_log, reply_path


def test_closures_call_author_and_judge_with_full_prompt(tmp_path):
    repo_root, author_log, complete_log, reply_path = build_repo(tmp_path)
    write_reply(reply_path, text="```json\n{\"result\": \"pass\", \"rationale\": \"ok\"}\n```")

    closures = generation_loop.make_closures("m", 4, repo_root)
    assert len(closures) == 2
    test_author, judge = closures

    authored = test_author(dict(BUNDLE))
    calls = read_log(author_log)
    assert len(calls) == 1
    assert calls[0]["bundle"] == BUNDLE
    assert calls[0]["model"] == "m"
    assert calls[0]["seed"] == 4
    assert Path(calls[0]["repo_root"]).resolve() == Path(repo_root).resolve()
    assert field(field(authored, "file"), "content") == "AUTHORED"

    verdict = judge(dict(BUNDLE))
    assert field(verdict, "result") == "pass"
    assert field(verdict, "rationale") == "ok"

    prompts = read_log(complete_log)
    assert len(prompts) == 1
    assert prompts[0]["model"] == "m"
    prompt = prompts[0]["prompt"]
    for needle in ("CRIT", "REQ", "IFACE", "CODE-MARK = 1"):
        assert needle in prompt, needle


def test_judge_fails_closed_on_bad_replies(tmp_path):
    repo_root, author_log, complete_log, reply_path = build_repo(tmp_path)
    _, judge = generation_loop.make_closures("m", 4, repo_root)

    cases = [
        {"text": json.dumps({"result": "maybe", "rationale": "x"}), "error": None},
        {"text": "no json", "error": None},
        {"text": None, "error": {"category": "network", "message": "backend unreachable"}},
    ]
    for i, case in enumerate(cases):
        write_reply(reply_path, text=case["text"], error=case["error"])
        verdict = judge(dict(BUNDLE))
        assert field(verdict, "result") == "fail", case
        rationale = field(verdict, "rationale")
        assert isinstance(rationale, str), case
        assert rationale.startswith("judge unavailable: "), (case, rationale)
        assert len(read_log(complete_log)) == i + 1