# hotdocs-criterion: sha256:37a93ef48d269911f24292e7f225baad7c49014351922bbf28c64a639dfaed2d
import json
from pathlib import Path

import generation_loop


VISION_TEXT = json.dumps({"result": "pass", "rationale": "fine"})
ENDPOINT_TEXT = json.dumps({"result": "fail", "rationale": "endpoint used"})
JUDGE_LINE = (
    "Judge only what these screenshots show; they are the pages the named "
    "criteria left open."
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def read_log(path):
    path = Path(path)
    if not path.is_file():
        return []
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [json.loads(line) for line in lines]


def build_repo(tmp_path, with_screenshots):
    repo_root = tmp_path / "repo"
    log_dir = tmp_path / "logs"
    log_dir.mkdir(parents=True)
    endpoint_log = log_dir / "endpoint.log"
    vision_log = log_dir / "vision.log"

    widget_dir = repo_root / "gen" / "widget"
    widget_dir.mkdir(parents=True)
    (widget_dir / "widget.py").write_text("def render():\n    return 'page'\n", encoding="utf-8")

    endpoint_dir = repo_root / "gen" / "llm-endpoint"
    endpoint_dir.mkdir(parents=True)
    endpoint_src = (
        "import json\n"
        "\n"
        "LOG = " + repr(str(endpoint_log)) + "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'prompt': prompt, 'model': model}) + '\\n')\n"
        "    return {'text': " + repr(ENDPOINT_TEXT) + ", 'model': model,\n"
        "            'backend': 'injected', 'model_call_error': None}\n"
    )
    (endpoint_dir / "llm_endpoint.py").write_text(endpoint_src, encoding="utf-8")

    vision_dir = repo_root / "gen" / "llm-vision"
    vision_dir.mkdir(parents=True)
    vision_src = (
        "import json\n"
        "\n"
        "SUPPORTED_PROVIDERS = ('anthropic', 'openai', 'openai-compatible', 'claude-cli')\n"
        "MAX_IMAGES = 8\n"
        "MAX_IMAGE_BYTES = 5000000\n"
        "LOG = " + repr(str(vision_log)) + "\n"
        "\n"
        "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        "                         claude_command='claude', backend=None):\n"
        "    record = {\n"
        "        'prompt': prompt,\n"
        "        'images': [str(p) for p in images],\n"
        "        'model': model,\n"
        "        'repo_root': None if repo_root is None else str(repo_root),\n"
        "    }\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(record) + '\\n')\n"
        "    return {'text': " + repr(VISION_TEXT) + ", 'model': 'm',\n"
        "            'backend': 'injected', 'model_call_error': None}\n"
    )
    (vision_dir / "llm_vision.py").write_text(vision_src, encoding="utf-8")

    shot_dir = repo_root / ".hotdocs" / "screenshots" / "widget" / "test_ac_widget_002"
    if with_screenshots:
        shot_dir.mkdir(parents=True)
        # Written in reverse order to make sure ordering comes from sorting.
        (shot_dir / "final-2.png").write_bytes(b"second-png-bytes")
        (shot_dir / "final-1.png").write_bytes(b"first-png-bytes")

    return repo_root, shot_dir, endpoint_log, vision_log


def make_bundle():
    return {
        "component_id": "comp-widget",
        "criterion_text": "Covers: R-WIDGET-001\nScreenshots: AC-WIDGET-002\nThe page looks right",
        "requirement_text": "REQ",
        "interface": "IFACE",
    }


def test_screenshot_judgment_uses_vision_with_sorted_images(tmp_path):
    repo_root, shot_dir, endpoint_log, vision_log = build_repo(tmp_path, with_screenshots=True)

    closures = generation_loop.make_closures("m", 0, repo_root)
    test_author, judge = closures

    result = judge(make_bundle())

    assert field(result, "result") == "pass"
    assert field(result, "rationale") == "fine"

    calls = read_log(vision_log)
    assert len(calls) == 1
    call = calls[0]

    images = [Path(p).resolve() for p in call["images"]]
    assert images == [
        (shot_dir / "final-1.png").resolve(),
        (shot_dir / "final-2.png").resolve(),
    ]
    assert call["model"] == "m"
    assert call["repo_root"] is not None
    assert Path(call["repo_root"]).resolve() == repo_root.resolve()

    prompt = call["prompt"]
    assert "The page looks right" in prompt
    assert "REQ" in prompt
    assert JUDGE_LINE in prompt

    assert read_log(endpoint_log) == []


def test_screenshot_judgment_without_screenshots_fails_without_calls(tmp_path):
    repo_root, shot_dir, endpoint_log, vision_log = build_repo(tmp_path, with_screenshots=False)
    assert not (repo_root / ".hotdocs" / "screenshots").exists()

    test_author, judge = generation_loop.make_closures("m", 0, repo_root)

    result = judge(make_bundle())

    assert field(result, "result") == "fail"
    assert field(result, "rationale") == "judge unavailable: no screenshots for AC-WIDGET-002"

    assert read_log(vision_log) == []
    assert read_log(endpoint_log) == []