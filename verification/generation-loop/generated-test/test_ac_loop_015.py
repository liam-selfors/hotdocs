# hotdocs-criterion: sha256:17e88f4fbd706a221ce3ccb942e33c80810b5aae047c65f94023318366513d14
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


TEST_REL = Path("verification") / "widget" / "generated-test" / "test_ac_w_1.py"


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _generator_src(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
        "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    _log({'call': 'generate', 'model': model, 'feedback': retry_feedback})\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'spec_bundle_hash': 'sha256:h',\n"
        "        'model': 'm',\n"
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


def _agentic_src(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        "                     wall_seconds=1800.0, claude_command='claude'):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'call': 'generate_agentic'}) + '\\n')\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'spec_bundle_hash': 'sha256:h',\n"
        "        'model': 'm',\n"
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
    )


def _surface_src(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'call': 'check_surface', 'component_id': component_id}) + '\\n')\n"
        "    return {'ok': True, 'findings': []}\n"
    )


def _verifier_src(log_path, pass_on_call):
    return (
        "import json\n"
        "from pathlib import Path\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "PASS_ON = " + repr(pass_on_call) + "\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'call': 'verify', 'component_id': component_id}) + '\\n')\n"
        "    with open(LOG) as f:\n"
        "        n = sum(1 for line in f if line.strip())\n"
        "    p = Path(repo_root) / 'verification' / 'widget' / 'generated-test' / 'test_ac_w_1.py'\n"
        "    if not p.exists():\n"
        "        p.parent.mkdir(parents=True, exist_ok=True)\n"
        "        p.write_text('x = 1')\n"
        "    if PASS_ON is not None and n == PASS_ON:\n"
        "        criteria = [{'id': 'AC-W-1', 'kind': 'generated-test', 'covers': 'R-W-1',\n"
        "                     'result': 'pass'}]\n"
        "        overall = 'pass'\n"
        "    else:\n"
        "        criteria = [{'id': 'AC-W-1', 'kind': 'generated-test', 'covers': 'R-W-1',\n"
        "                     'result': 'fail', 'failure_origin': 'implementation',\n"
        "                     'failure_detail': {'message': 'kind differs', 'expected': 'a',\n"
        "                                        'actual': 'b'}}]\n"
        "        overall = 'fail'\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': criteria,\n"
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
        "        'overall': overall,\n"
        "    }\n"
    )


def _test_author_src(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'call': 'author_test'}) + '\\n')\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'criterion_id': 'AC-W-1',\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': 'verification/widget/generated-test/test_ac_w_1.py',\n"
        "                 'content': 'x = 1'},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )


def _llm_endpoint_src(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'call': 'complete'}) + '\\n')\n"
        "    return {'text': 'pass', 'model': 'm', 'backend': 'injected', 'model_call_error': None}\n"
    )


def _llm_vision_src(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        "                         claude_command='claude', backend=None):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'call': 'complete_with_images'}) + '\\n')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n"
    )


def _make_repo(tmp_path, pass_on_call=None):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True)
    repo_root.mkdir(parents=True)

    test_file = repo_root / TEST_REL
    _write(test_file, "x = 1")

    gen = repo_root / "gen"
    _write(gen / "generator" / "generator.py", _generator_src(logs / "generator.log"))
    _write(gen / "agentic-generator" / "agentic_generator.py", _agentic_src(logs / "agentic.log"))
    _write(gen / "surface-checker" / "surface_checker.py", _surface_src(logs / "surface.log"))
    _write(gen / "verifier-orchestrator" / "verifier_orchestrator.py",
           _verifier_src(logs / "verify.log", pass_on_call))
    _write(gen / "test-author" / "test_author.py", _test_author_src(logs / "author.log"))
    _write(gen / "llm-endpoint" / "llm_endpoint.py", _llm_endpoint_src(logs / "endpoint.log"))
    _write(gen / "llm-vision" / "llm_vision.py", _llm_vision_src(logs / "vision.log"))
    return repo_root, logs, test_file


def _generate_calls(logs):
    path = logs / "generator.log"
    if not path.exists():
        return 0
    count = 0
    for line in path.read_text().splitlines():
        if line.strip() and json.loads(line)["call"] == "generate":
            count += 1
    return count


def test_repeat_deletes_unchanged_test_once_then_stops(tmp_path):
    repo_root, logs, test_file = _make_repo(tmp_path)

    result = generation_loop.run_attempts(
        "comp-widget", {"component_id": "comp-widget"}, repo_root, "m",
        max_attempts=5)

    assert _generate_calls(logs) == 3
    attempts = field(result, "attempts")
    assert [field(a, "reauthored_tests") for a in attempts] == [[], ["AC-W-1"], []]
    assert field(result, "stop_reason") == "repeated_failure"


def test_repeat_on_last_allowed_attempt_deletes_nothing(tmp_path):
    repo_root, logs, test_file = _make_repo(tmp_path)

    result = generation_loop.run_attempts(
        "comp-widget", {"component_id": "comp-widget"}, repo_root, "m",
        max_attempts=2)

    assert _generate_calls(logs) == 2
    attempts = field(result, "attempts")
    assert [field(a, "reauthored_tests") for a in attempts] == [[], []]
    assert test_file.exists()
    assert field(result, "stop_reason") == "repeated_failure"


def test_pass_after_reauthoring_stops_passed(tmp_path):
    repo_root, logs, test_file = _make_repo(tmp_path, pass_on_call=3)

    result = generation_loop.run_attempts(
        "comp-widget", {"component_id": "comp-widget"}, repo_root, "m",
        max_attempts=5)

    assert _generate_calls(logs) == 3
    assert field(result, "stop_reason") == "passed"