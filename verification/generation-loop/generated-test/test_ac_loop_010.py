# hotdocs-criterion: sha256:d3c0e3dd6c14b281febf1cd8c398e8fc33e7d8a4f8935d4fa08a7b411a57d487
import json
from pathlib import Path

import generation_loop


JUDGE_LINE = "Judge only what these screenshots show; they are the pages the named criteria left open."

BUNDLE = {
    "component_id": "comp-widget",
    "criterion_text": "Covers: R-WIDGET-001\nScreenshots: AC-WIDGET-002\nThe page looks right",
    "requirement_text": "REQ",
    "interface": "IFACE",
}

VISION_REPLY = {
    "text": "{\"result\": \"pass\", \"rationale\": \"fine\"}",
    "model": "m",
    "backend": "injected",
    "model_call_error": None,
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _read_log(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _build_repo(repo_root, logs, with_screenshots):
    _write(repo_root / "gen" / "widget" / "widget.py", "def widget():\n    return 1\n")

    endpoint_log = logs / "endpoint.log"
    vision_log = logs / "vision.log"
    author_log = logs / "author.log"

    endpoint_src = (
        "import json\n"
        "LOG = " + repr(str(endpoint_log)) + "\n"
        "DEFAULT_TIMEOUT_SECONDS = 600\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'prompt': prompt, 'model': model}) + '\\n')\n"
        "    return " + repr({"text": "{\"result\": \"fail\", \"rationale\": \"endpoint\"}",
                              "model": "m", "backend": "mock", "model_call_error": None}) + "\n"
    )
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", endpoint_src)

    vision_src = (
        "import json\n"
        "LOG = " + repr(str(vision_log)) + "\n"
        "SUPPORTED_PROVIDERS = ('anthropic', 'openai', 'openai-compatible', 'claude-cli')\n"
        "MAX_IMAGES = 8\n"
        "MAX_IMAGE_BYTES = 5000000\n"
        "def complete_with_images(prompt, images, model, *, repo_root=None, claude_command='claude', backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'prompt': prompt, 'images': [str(i) for i in images],\n"
        "                            'model': model,\n"
        "                            'repo_root': None if repo_root is None else str(repo_root)}) + '\\n')\n"
        "    return " + repr(VISION_REPLY) + "\n"
    )
    _write(repo_root / "gen" / "llm-vision" / "llm_vision.py", vision_src)

    author_src = (
        "import json\n"
        "LOG = " + repr(str(author_log)) + "\n"
        "GATE_VERSION = 'generated_test@3.0.0'\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'model': model}) + '\\n')\n"
        "    return {'component_id': 'comp-widget', 'criterion_id': 'AC-WIDGET-002', 'model': model,\n"
        "            'seed': seed, 'prompt_version': 'v1', 'cache_hit': False, 'file': None,\n"
        "            'model_call_error': None, 'repair_attempts': 0, 'probe_findings': []}\n"
    )
    _write(repo_root / "gen" / "test-author" / "test_author.py", author_src)

    shots = repo_root / ".hotdocs" / "screenshots" / "widget" / "test_ac_widget_002"
    if with_screenshots:
        shots.mkdir(parents=True, exist_ok=True)
        (shots / "final-2.png").write_bytes(b"\x89PNG-two")
        (shots / "final-1.png").write_bytes(b"\x89PNG-one")
    return endpoint_log, vision_log, shots


def test_screenshot_judgment_calls_vision_once(tmp_path):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir()
    endpoint_log, vision_log, shots = _build_repo(repo_root, logs, True)

    test_author, judge = generation_loop.make_closures("m", 0, repo_root)
    verdict = judge(dict(BUNDLE))

    assert field(verdict, "result") == "pass"
    assert field(verdict, "rationale") == "fine"
    if isinstance(verdict, dict):
        assert verdict == {"result": "pass", "rationale": "fine"}

    calls = _read_log(vision_log)
    assert len(calls) == 1
    call = calls[0]
    expected = [(shots / "final-1.png").resolve(), (shots / "final-2.png").resolve()]
    assert [Path(p).resolve() for p in call["images"]] == expected
    assert call["model"] == "m"
    assert call["repo_root"] is not None
    assert Path(call["repo_root"]).resolve() == repo_root.resolve()
    assert "The page looks right" in call["prompt"]
    assert "REQ" in call["prompt"]
    assert JUDGE_LINE in call["prompt"]

    assert _read_log(endpoint_log) == []


def test_screenshot_judgment_without_screenshots_fails_without_call(tmp_path):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir()
    endpoint_log, vision_log, _ = _build_repo(repo_root, logs, False)
    assert not (repo_root / ".hotdocs" / "screenshots").exists()

    test_author, judge = generation_loop.make_closures("m", 0, repo_root)
    verdict = judge(dict(BUNDLE))

    assert field(verdict, "result") == "fail"
    assert field(verdict, "rationale") == "judge unavailable: no screenshots for AC-WIDGET-002"
    if isinstance(verdict, dict):
        assert verdict == {"result": "fail",
                           "rationale": "judge unavailable: no screenshots for AC-WIDGET-002"}

    assert _read_log(vision_log) == []
    assert _read_log(endpoint_log) == []