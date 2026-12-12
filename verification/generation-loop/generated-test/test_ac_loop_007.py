# hotdocs-criterion: sha256:1176765076dc1aa5cdbde914660e93897039b4323be36447d7d70cd270ec023d
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _test_file(repo_root):
    return repo_root / "verification" / "widget" / "generated-test" / "test_ac_w_1.py"


def _plant_stand_ins(repo_root, log_path, rewrite):
    gen = repo_root / "gen"
    log_repr = repr(str(log_path))
    test_file_repr = repr(str(_test_file(repo_root)))

    generator_src = (
        "import json\n"
        "GATE_VERSION = 'generator@3.2.0'\n"
        "PROMPT_VERSION = 'v12'\n"
        "LOG = " + log_repr + "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry) + '\\n')\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    _log({'call': 'generate', 'model': model, 'feedback': retry_feedback})\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
        "        'model': model,\n"
        "        'prompt_version': PROMPT_VERSION,\n"
        "        'cache_hit': False,\n"
        "        'files': {'widget.py': 'def widget():\\n    return 1\\n'},\n"
        "        'model_call_error': None,\n"
        "        'refused': None,\n"
        "        'retry_feedback': retry_feedback,\n"
        "        'mode': 'single',\n"
        "        'transcript_sha256': None,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
        "def commit_cache(result, repo_root=None):\n"
        "    _log({'call': 'commit_cache'})\n"
        "    return None\n"
    )
    _write(gen / "generator" / "generator.py", generator_src)

    agentic_src = (
        "import json\n"
        "AGENT_PROMPT_VERSION = 'agent-v2'\n"
        "CONTAINER_ENGINES = ('podman', 'docker')\n"
        "LOG = " + log_repr + "\n"
        "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        "                     wall_seconds=1800.0, claude_command='claude'):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'call': 'generate_agentic'}) + '\\n')\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
        "        'model': model,\n"
        "        'prompt_version': AGENT_PROMPT_VERSION,\n"
        "        'cache_hit': False,\n"
        "        'files': {'widget.py': 'def widget():\\n    return 1\\n'},\n"
        "        'model_call_error': None,\n"
        "        'refused': None,\n"
        "        'retry_feedback': retry_feedback,\n"
        "        'mode': 'agentic',\n"
        "        'transcript_sha256': None,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
    )
    _write(gen / "agentic-generator" / "agentic_generator.py", agentic_src)

    surface_src = (
        "import json\n"
        "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "LOG = " + log_repr + "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'call': 'check_surface', 'component_id': component_id}) + '\\n')\n"
        "    return {'ok': True, 'findings': []}\n"
    )
    _write(gen / "surface-checker" / "surface_checker.py", surface_src)

    verify_src = (
        "import json\n"
        "from pathlib import Path\n"
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "LOG = " + log_repr + "\n"
        "TEST_FILE = " + test_file_repr + "\n"
        "REWRITE = " + repr(bool(rewrite)) + "\n"
        "def _count_verify_calls():\n"
        "    try:\n"
        "        with open(LOG, encoding='utf-8') as fh:\n"
        "            lines = fh.read().splitlines()\n"
        "    except FileNotFoundError:\n"
        "        return 0\n"
        "    return sum(1 for line in lines if json.loads(line).get('call') == 'verify')\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    n = _count_verify_calls() + 1\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'call': 'verify', 'component_id': component_id, 'n': n}) + '\\n')\n"
        "    if REWRITE:\n"
        "        p = Path(TEST_FILE)\n"
        "        p.parent.mkdir(parents=True, exist_ok=True)\n"
        "        p.write_text('x = ' + str(100 + n) + '\\n', encoding='utf-8')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [\n"
        "            {'id': 'AC-W-1', 'kind': 'generated-test', 'result': 'fail',\n"
        "             'failure_origin': 'implementation', 'covers': 'R-W-1'},\n"
        "        ],\n"
        "        'requirement_results': {'R-W-1': 'fail'},\n"
        "        'interface_drift': False,\n"
        "        'mutation_score': None,\n"
        "        'mutation_error': None,\n"
        "        'mutation_threshold': None,\n"
        "        'mutation_mutants': None,\n"
        "        'mutation_killed': None,\n"
        "        'mutation_survivors': [],\n"
        "        'assets': [],\n"
        "        'drivers': [],\n"
        "        'overall': 'fail',\n"
        "    }\n"
    )
    _write(gen / "verifier-orchestrator" / "verifier_orchestrator.py", verify_src)

    author_src = (
        "import json\n"
        "GATE_VERSION = 'generated_test@3.0.0'\n"
        "LOG = " + log_repr + "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'call': 'author_test'}) + '\\n')\n"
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
    _write(gen / "test-author" / "test_author.py", author_src)

    endpoint_src = (
        "import json\n"
        "DEFAULT_TIMEOUT_SECONDS = 600\n"
        "LOG = " + log_repr + "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'call': 'complete'}) + '\\n')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'mock', 'model_call_error': None}\n"
    )
    _write(gen / "llm-endpoint" / "llm_endpoint.py", endpoint_src)

    vision_src = (
        "import json\n"
        "SUPPORTED_PROVIDERS = ('anthropic', 'openai', 'openai-compatible', 'claude-cli')\n"
        "MAX_IMAGES = 8\n"
        "MAX_IMAGE_BYTES = 5000000\n"
        "LOG = " + log_repr + "\n"
        "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        "                         claude_command='claude', backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'call': 'complete_with_images'}) + '\\n')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n"
    )
    _write(gen / "llm-vision" / "llm_vision.py", vision_src)


def _setup(tmp_path, rewrite):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _plant_stand_ins(repo_root, log_path, rewrite)
    _write(_test_file(repo_root), "x = 1")
    return repo_root, log_path


def _calls(log_path, name):
    if not log_path.exists():
        return []
    entries = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [e for e in entries if e.get("call") == name]


def _run(repo_root, max_attempts):
    return generation_loop.run_attempts(
        "comp-widget",
        {"component_id": "comp-widget"},
        repo_root,
        "mock-model",
        max_attempts=max_attempts,
    )


def test_unchanged_test_file_failing_twice_is_deleted_once(tmp_path):
    repo_root, log_path = _setup(tmp_path, rewrite=False)
    result = _run(repo_root, 3)
    attempts = field(result, "attempts")
    assert [a["reauthored_tests"] for a in attempts] == [[], ["AC-W-1"], []]
    assert len(_calls(log_path, "verify")) == 3
    assert not _test_file(repo_root).exists()


def test_test_file_changing_each_attempt_is_never_deleted(tmp_path):
    repo_root, log_path = _setup(tmp_path, rewrite=True)
    result = _run(repo_root, 3)
    attempts = field(result, "attempts")
    assert len(attempts) == 3
    assert all(a["reauthored_tests"] == [] for a in attempts)
    assert len(_calls(log_path, "verify")) == 3
    assert _test_file(repo_root).exists()


def test_no_deletion_when_no_attempt_follows(tmp_path):
    repo_root, log_path = _setup(tmp_path, rewrite=False)
    result = _run(repo_root, 2)
    attempts = field(result, "attempts")
    assert len(attempts) == 2
    assert [a["reauthored_tests"] for a in attempts] == [[], []]
    assert len(_calls(log_path, "verify")) == 2
    assert _test_file(repo_root).exists()
    assert _test_file(repo_root).read_text(encoding="utf-8") == "x = 1"