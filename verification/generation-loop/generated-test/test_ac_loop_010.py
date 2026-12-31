# hotdocs-criterion: sha256:a4ce948411e5df0d92d168948da4917abe5740435366bddb8b14235e7a616911
import json
from pathlib import Path

import generation_loop


VISION_REPLY = '{"result": "pass", "rationale": "fine"}'
JUDGE_LINE = "Judge only what these screenshots show; they are the pages the named criteria left open."

BUNDLE = {
    "component_id": "comp-widget",
    "criterion_text": "Covers: R-WIDGET-001\nScreenshots: AC-WIDGET-002\nThe page looks right",
    "requirement_text": "REQ",
    "interface": "IFACE",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _endpoint_source(log):
    return (
        "import json\n"
        "LOG = " + repr(str(log)) + "\n"
        "DEFAULT_TIMEOUT_SECONDS = 600\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'prompt': prompt, 'model': model}) + '\\n')\n"
        "    return {'text': " + repr(VISION_REPLY) + ", 'model': 'm', "
        "'backend': 'injected', 'model_call_error': None}\n"
    )


def _vision_source(log):
    return (
        "import json\n"
        "LOG = " + repr(str(log)) + "\n"
        "SUPPORTED_PROVIDERS = ('anthropic', 'openai', 'openai-compatible', 'claude-cli')\n"
        "MAX_IMAGES = 8\n"
        "MAX_IMAGE_BYTES = 5000000\n"
        "def complete_with_images(prompt, images, model, *, repo_root=None, "
        "claude_command='claude', backend=None):\n"
        "    record = {'prompt': prompt, 'images': [str(i) for i in images], "
        "'model': model, 'repo_root': None if repo_root is None else str(repo_root)}\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(record) + '\\n')\n"
        "    return {'text': " + repr(VISION_REPLY) + ", 'model': 'm', "
        "'backend': 'injected', 'model_call_error': None}\n"
    )


def _test_author_source(log):
    return (
        "import json\n"
        "LOG = " + repr(str(log)) + "\n"
        "GATE_VERSION = 'generated_test@3.0.0'\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'model': model}) + '\\n')\n"
        "    return {'authored': True}\n"
    )


def _setup(tmp_path, with_screenshots):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir()
    endpoint_log = logs / "endpoint.log"
    vision_log = logs / "vision.log"
    author_log = logs / "author.log"

    _write(repo_root / "gen" / "widget" / "widget.py", "X = 1\n")
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", _endpoint_source(endpoint_log))
    _write(repo_root / "gen" / "llm-vision" / "llm_vision.py", _vision_source(vision_log))
    _write(repo_root / "gen" / "test-author" / "test_author.py", _test_author_source(author_log))

    shots = repo_root / ".hotdocs" / "screenshots" / "widget" / "test_ac_widget_002"
    if with_screenshots:
        shots.mkdir(parents=True)
        # Written out of name order, so only sorting gives final-1 then final-2.
        (shots / "final-2.png").write_bytes(b"second image bytes")
        (shots / "final-1.png").write_bytes(b"first image bytes")
    return repo_root, endpoint_log, vision_log, shots


def _read_log(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_screenshot_judgment_uses_vision_with_sorted_images(tmp_path):
    repo_root, endpoint_log, vision_log, shots = _setup(tmp_path, with_screenshots=True)

    test_author, judge = generation_loop.make_closures("m", 0, repo_root)
    out = judge(dict(BUNDLE))

    assert field(out, "result") == "pass"
    assert field(out, "rationale") == "fine"
    if isinstance(out, dict):
        assert out == {"result": "pass", "rationale": "fine"}

    calls = _read_log(vision_log)
    assert len(calls) == 1
    call = calls[0]

    expected_images = [shots / "final-1.png", shots / "final-2.png"]
    assert len(call["images"]) == 2
    assert [Path(p).resolve() for p in call["images"]] == [p.resolve() for p in expected_images]

    assert call["model"] == "m"
    assert call["repo_root"] is not None
    assert Path(call["repo_root"]).resolve() == repo_root.resolve()

    prompt = call["prompt"]
    assert "The page looks right" in prompt
    assert "REQ" in prompt
    assert JUDGE_LINE in prompt

    assert _read_log(endpoint_log) == []


def test_screenshot_judgment_without_screenshots_fails_without_calls(tmp_path):
    repo_root, endpoint_log, vision_log, shots = _setup(tmp_path, with_screenshots=False)
    assert not (repo_root / ".hotdocs" / "screenshots").exists()

    test_author, judge = generation_loop.make_closures("m", 0, repo_root)
    out = judge(dict(BUNDLE))

    assert field(out, "result") == "fail"
    assert field(out, "rationale") == "judge unavailable: no screenshots for AC-WIDGET-002"
    if isinstance(out, dict):
        assert out == {
            "result": "fail",
            "rationale": "judge unavailable: no screenshots for AC-WIDGET-002",
        }

    assert _read_log(vision_log) == []
    assert _read_log(endpoint_log) == []