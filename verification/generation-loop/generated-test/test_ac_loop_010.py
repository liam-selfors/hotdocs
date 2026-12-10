# hotdocs-criterion: sha256:55197e5701f70c0b20f510c11cefc349d1b64a97da5d137a5cca0c4c4161d972
import json
from pathlib import Path

import generation_loop


JUDGE_LINE = "Judge only what these screenshots show; they are the pages the named criteria left open."
REPLY_TEXT = json.dumps({"result": "pass", "rationale": "fine"})


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_repo(root, logs, with_screenshots):
    _write(root / "gen" / "widget" / "widget.py", "def widget():\n    return 1\n")

    endpoint_log = logs / "endpoint.log"
    vision_log = logs / "vision.log"
    author_log = logs / "author.log"

    endpoint_src = (
        "import json\n"
        "LOG = " + repr(str(endpoint_log)) + "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'prompt': prompt, 'model': model}) + '\\n')\n"
        "    return {'text': " + repr(REPLY_TEXT) + ", 'model': model, "
        "'backend': 'injected', 'model_call_error': None}\n"
    )
    _write(root / "gen" / "llm-endpoint" / "llm_endpoint.py", endpoint_src)

    vision_src = (
        "import json\n"
        "LOG = " + repr(str(vision_log)) + "\n"
        "\n"
        "def complete_with_images(prompt, images, model, *, repo_root=None, "
        "claude_command='claude', backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'prompt': prompt, "
        "'images': [str(i) for i in images], 'model': model, "
        "'repo_root': None if repo_root is None else str(repo_root)}) + '\\n')\n"
        "    return {'text': " + repr(REPLY_TEXT) + ", 'model': 'm', "
        "'backend': 'injected', 'model_call_error': None}\n"
    )
    _write(root / "gen" / "llm-vision" / "llm_vision.py", vision_src)

    author_src = (
        "import json\n"
        "LOG = " + repr(str(author_log)) + "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'model': model, 'seed': seed}) + '\\n')\n"
        "    return {'component_id': 'comp-widget', 'criterion_id': 'AC-WIDGET-001', "
        "'model': model, 'seed': seed, 'prompt_version': 'v1', 'cache_hit': False, "
        "'file': None, 'model_call_error': None, 'repair_attempts': 0, "
        "'probe_findings': []}\n"
    )
    _write(root / "gen" / "test-author" / "test_author.py", author_src)

    shots = root / ".hotdocs" / "screenshots" / "widget" / "test_ac_widget_002"
    if with_screenshots:
        shots.mkdir(parents=True, exist_ok=True)
        (shots / "final-2.png").write_bytes(b"\x89PNG-two")
        (shots / "final-1.png").write_bytes(b"\x89PNG-one")

    return endpoint_log, vision_log, shots


def _read_log(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _bundle():
    return {
        "component_id": "comp-widget",
        "criterion_text": "Covers: R-WIDGET-001\nScreenshots: AC-WIDGET-002\nThe page looks right",
        "requirement_text": "REQ",
        "interface": "IFACE",
    }


def test_screenshot_judgment_uses_vision(tmp_path):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir()
    endpoint_log, vision_log, shots = _build_repo(repo_root, logs, True)

    closures = generation_loop.make_closures("m", 0, repo_root)
    test_author, judge = closures

    result = judge(_bundle())
    assert field(result, "result") == "pass"
    assert field(result, "rationale") == "fine"
    if isinstance(result, dict):
        assert result == {"result": "pass", "rationale": "fine"}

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


def test_screenshot_judgment_without_screenshots(tmp_path):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir()
    endpoint_log, vision_log, _ = _build_repo(repo_root, logs, False)
    assert not (repo_root / ".hotdocs" / "screenshots").exists()

    test_author, judge = generation_loop.make_closures("m", 0, repo_root)

    result = judge(_bundle())
    assert field(result, "result") == "fail"
    assert field(result, "rationale") == "judge unavailable: no screenshots for AC-WIDGET-002"
    if isinstance(result, dict):
        assert result == {
            "result": "fail",
            "rationale": "judge unavailable: no screenshots for AC-WIDGET-002",
        }

    assert _read_log(vision_log) == []
    assert _read_log(endpoint_log) == []