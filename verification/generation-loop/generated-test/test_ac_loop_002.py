# hotdocs-criterion: sha256:55178886fd070d4d2eaa0fe54d713175cf50b9e56feaa7cac7f5721fdd27cb4a
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON = (
    "import json\n"
    "\n"
    "def _log(entry):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(entry) + '\\n')\n"
    "\n"
    "def _count(name):\n"
    "    n = 0\n"
    "    try:\n"
    "        with open(LOG, 'r', encoding='utf-8') as fh:\n"
    "            for line in fh:\n"
    "                line = line.strip()\n"
    "                if line and json.loads(line).get('call') == name:\n"
    "                    n += 1\n"
    "    except FileNotFoundError:\n"
    "        pass\n"
    "    return n\n"
    "\n"
)


GENERATOR_SRC = (
    "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
    "    _log({'call': 'generate', 'model': model, 'feedback': retry_feedback})\n"
    "    return {\n"
    "        'component_id': 'comp-widget',\n"
    "        'spec_bundle_hash': 'sha256:h',\n"
    "        'model': model,\n"
    "        'prompt_version': 'v1',\n"
    "        'cache_hit': False,\n"
    "        'files': {'widget.py': 'X = 1'},\n"
    "        'model_call_error': None,\n"
    "        'refused': None,\n"
    "        'retry_feedback': retry_feedback,\n"
    "        'mode': 'single',\n"
    "        'transcript_sha256': None,\n"
    "        'turns': 1,\n"
    "        'tool_calls': 0,\n"
    "        'isolation': None,\n"
    "    }\n"
    "\n"
    "def commit_cache(result, repo_root=None):\n"
    "    _log({'call': 'commit_cache'})\n"
    "    return None\n"
)

AGENTIC_SRC = (
    "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
    "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
    "                     wall_seconds=1800.0, claude_command='claude'):\n"
    "    _log({'call': 'generate_agentic'})\n"
    "    raise RuntimeError('generate_agentic must not be called in single mode')\n"
)

SURFACE_SRC = (
    "def check_surface(component_id, repo_root, code_dir=None):\n"
    "    n = _count('check_surface')\n"
    "    _log({'call': 'check_surface', 'component_id': component_id})\n"
    "    if n == 0:\n"
    "        return {'ok': False, 'findings': [{'kind': 'import_error', 'message': 'm'}]}\n"
    "    return {'ok': True, 'findings': []}\n"
)

VERIFIER_SRC = (
    "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
    "    _log({'call': 'verify', 'component_id': component_id,\n"
    "          'judge_callable': callable(judge),\n"
    "          'test_author_callable': callable(test_author)})\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [],\n"
    "        'requirement_results': {},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': 1.0,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 10,\n"
    "        'mutation_killed': 10,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'containment': 'contained by the caller',\n"
    "        'overall': 'pass',\n"
    "    }\n"
)

TEST_AUTHOR_SRC = (
    "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
    "    _log({'call': 'author_test'})\n"
    "    return {'file': None, 'model_call_error': None}\n"
)

LLM_ENDPOINT_SRC = (
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    _log({'call': 'complete'})\n"
    "    return {'text': 'pass', 'model': 'm', 'backend': 'injected', 'model_call_error': None}\n"
)

LLM_VISION_SRC = (
    "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
    "                         claude_command='claude', backend=None):\n"
    "    _log({'call': 'complete_with_images'})\n"
    "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n"
)


def _write_stand_in(repo_root, slug, body, log_path):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    src = "LOG = " + repr(str(log_path)) + "\n" + COMMON + body
    (d / (module_name + ".py")).write_text(src, encoding="utf-8")


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_loop_002_surface_failed_then_passed(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    _write_stand_in(repo_root, "generator", GENERATOR_SRC, log_path)
    _write_stand_in(repo_root, "agentic-generator", AGENTIC_SRC, log_path)
    _write_stand_in(repo_root, "surface-checker", SURFACE_SRC, log_path)
    _write_stand_in(repo_root, "verifier-orchestrator", VERIFIER_SRC, log_path)
    _write_stand_in(repo_root, "test-author", TEST_AUTHOR_SRC, log_path)
    _write_stand_in(repo_root, "llm-endpoint", LLM_ENDPOINT_SRC, log_path)
    _write_stand_in(repo_root, "llm-vision", LLM_VISION_SRC, log_path)

    bundle = {"component_id": "comp-widget"}

    result = generation_loop.run_attempts("comp-widget", bundle, repo_root, "m")

    attempts = field(result, "attempts")
    assert len(attempts) == 2, attempts

    first, second = attempts[0], attempts[1]

    assert field(first, "outcome") == "surface_failed"
    assert field(first, "surface_ok") is False
    assert field(first, "overall") is None

    assert field(second, "outcome") == "passed"
    assert field(second, "surface_ok") is True
    assert field(second, "overall") == "pass"

    calls = _read_log(log_path)
    surface_calls = [c for c in calls if c["call"] == "check_surface"]
    assert len(surface_calls) == 2, calls

    verify_calls = [c for c in calls if c["call"] == "verify"]
    assert len(verify_calls) == 1, calls
    assert verify_calls[0]["judge_callable"] is True
    assert verify_calls[0]["test_author_callable"] is True

    # verify ran only after the second (passing) surface check
    names = [c["call"] for c in calls]
    second_surface_index = [i for i, n in enumerate(names) if n == "check_surface"][1]
    assert names.index("verify") > second_surface_index