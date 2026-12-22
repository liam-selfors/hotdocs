# hotdocs-criterion: sha256:1b5f30e7b7c8d20e1c95a2587b83d9ba33c27e6fa6c80b767cfef48a3846c2fe
import json
from pathlib import Path

import generation_loop


JUDGE_LINE = "Judge only what these screenshots show; they are the pages the named criteria left open."


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _endpoint_source(log_path):
    return (
        "import json\n"
        "\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'prompt': prompt, 'model': model}) + '\\n')\n"
        "    return {'text': " + repr('{"result": "fail", "rationale": "wrong path"}') + ",\n"
        "            'model': model, 'backend': 'injected', 'model_call_error': None}\n"
    )


def _vision_source(log_path):
    return (
        "import json\n"
        "\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "SUPPORTED_PROVIDERS = ('anthropic', 'openai', 'openai-compatible', 'claude-cli')\n"
        "MAX_IMAGES = 8\n"
        "MAX_IMAGE_BYTES = 5000000\n"
        "\n"
        "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        "                         claude_command='claude', backend=None):\n"
        "    record = {\n"
        "        'prompt': prompt,\n"
        "        'images': [str(p) for p in images],\n"
        "        'model': model,\n"
        "        'repo_root': None if repo_root is None else str(repo_root),\n"
        "    }\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(record) + '\\n')\n"
        "    return {'text': " + repr('{"result": "pass", "rationale": "fine"}') + ",\n"
        "            'model': 'm', 'backend': 'injected', 'model_call_error': None}\n"
    )


def _read_log(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _setup(repo_root, logs_dir, with_screenshots):
    repo_root.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)
    endpoint_log = logs_dir / "endpoint.log"
    vision_log = logs_dir / "vision.log"
    _write(repo_root / "gen" / "widget" / "widget.py", "def widget():\n    return 1\n")
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", _endpoint_source(endpoint_log))
    _write(repo_root / "gen" / "llm-vision" / "llm_vision.py", _vision_source(vision_log))
    shots = repo_root / ".hotdocs" / "screenshots" / "widget" / "test_ac_widget_002"
    if with_screenshots:
        shots.mkdir(parents=True, exist_ok=True)
        (shots / "final-2.png").write_bytes(b"\x89PNG second")
        (shots / "final-1.png").write_bytes(b"\x89PNG first")
    return endpoint_log, vision_log, shots


BUNDLE = {
    "component_id": "comp-widget",
    "criterion_text": "Covers: R-WIDGET-001\nScreenshots: AC-WIDGET-002\nThe page looks right",
    "requirement_text": "REQ",
    "interface": "IFACE",
}


def test_screenshot_judgment_uses_llm_vision(tmp_path):
    repo_root = tmp_path / "repo"
    endpoint_log, vision_log, shots = _setup(repo_root, tmp_path / "logs", True)

    closures = generation_loop.make_closures("m", 0, repo_root)
    test_author, judge = closures

    result = judge(dict(BUNDLE))

    assert field(result, "result") == "pass"
    assert field(result, "rationale") == "fine"
    if isinstance(result, dict):
        assert result == {"result": "pass", "rationale": "fine"}

    calls = _read_log(vision_log)
    assert len(calls) == 1
    call = calls[0]
    expected_images = [
        (shots / "final-1.png").resolve(),
        (shots / "final-2.png").resolve(),
    ]
    assert [Path(p).resolve() for p in call["images"]] == expected_images
    assert call["model"] == "m"
    assert call["repo_root"] is not None
    assert Path(call["repo_root"]).resolve() == repo_root.resolve()
    assert "The page looks right" in call["prompt"]
    assert "REQ" in call["prompt"]
    assert JUDGE_LINE in call["prompt"]

    assert _read_log(endpoint_log) == []


def test_screenshot_judgment_without_screenshots_fails_without_call(tmp_path):
    repo_root = tmp_path / "repo"
    endpoint_log, vision_log, shots = _setup(repo_root, tmp_path / "logs", False)
    assert not (repo_root / ".hotdocs" / "screenshots").exists()

    test_author, judge = generation_loop.make_closures("m", 0, repo_root)

    result = judge(dict(BUNDLE))

    assert field(result, "result") == "fail"
    assert field(result, "rationale") == "judge unavailable: no screenshots for AC-WIDGET-002"
    if isinstance(result, dict):
        assert result == {
            "result": "fail",
            "rationale": "judge unavailable: no screenshots for AC-WIDGET-002",
        }

    assert _read_log(vision_log) == []
    assert _read_log(endpoint_log) == []