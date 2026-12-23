# hotdocs-criterion: sha256:0cf5f81969f6dac7eea58f07d09843bd79b44bbebc7228f406e1f033add99fce
import json
from pathlib import Path

import generation_loop


COMPONENT_ID = "comp-foo"
MODEL = "mock-model"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


_COMMON = (
    "import json\n"
    "\n"
    "def _log(entry):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(entry) + '\\n')\n"
    "\n"
    "def _count(fn):\n"
    "    try:\n"
    "        with open(LOG, encoding='utf-8') as fh:\n"
    "            return sum(1 for line in fh if line.strip() and json.loads(line)['fn'] == fn)\n"
    "    except FileNotFoundError:\n"
    "        return 0\n"
    "\n"
    "def _field(value, name):\n"
    "    if isinstance(value, dict):\n"
    "        return value.get(name)\n"
    "    return getattr(value, name, None)\n"
    "\n"
    "def _result(n, mode, feedback):\n"
    "    return {\n"
    "        'component_id': 'comp-foo',\n"
    "        'spec_bundle_hash': 'sha256:gen-' + str(n),\n"
    "        'model': 'mock-model',\n"
    "        'prompt_version': 'v12',\n"
    "        'cache_hit': False,\n"
    "        'files': {'foo.py': 'VALUE = ' + str(n) + '\\n'},\n"
    "        'model_call_error': None,\n"
    "        'refused': None,\n"
    "        'retry_feedback': feedback,\n"
    "        'mode': mode,\n"
    "        'transcript_sha256': None,\n"
    "        'turns': 1,\n"
    "        'tool_calls': 0,\n"
    "        'isolation': None,\n"
    "    }\n"
    "\n"
)

_GENERATOR = (
    "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
    "    n = _count('generate') + 1\n"
    "    _log({'fn': 'generate', 'n': n, 'feedback': retry_feedback})\n"
    "    return _result(n, 'single', retry_feedback)\n"
    "\n"
    "def commit_cache(result, repo_root=None):\n"
    "    _log({'fn': 'commit_cache', 'hash': _field(result, 'spec_bundle_hash'),\n"
    "          'obj_id': id(result)})\n"
    "    return None\n"
)

_AGENTIC = (
    "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
    "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
    "                     wall_seconds=1800.0, claude_command='claude'):\n"
    "    n = _count('generate_agentic') + 1\n"
    "    _log({'fn': 'generate_agentic', 'n': n, 'feedback': retry_feedback})\n"
    "    return _result(n, 'agentic', retry_feedback)\n"
)

_SURFACE = (
    "def check_surface(component_id, repo_root, code_dir=None):\n"
    "    _log({'fn': 'check_surface'})\n"
    "    return {'ok': True, 'findings': []}\n"
)

_VERIFY_TAIL = (
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    n = _count('verify')\n"
    "    _log({'fn': 'verify', 'n': n + 1})\n"
    "    overall = OUTCOMES[min(n, len(OUTCOMES) - 1)]\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [],\n"
    "        'requirement_results': {},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': None,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': None,\n"
    "        'mutation_mutants': None,\n"
    "        'mutation_killed': None,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'overall': overall,\n"
    "    }\n"
)

_TEST_AUTHOR = (
    "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
    "    _log({'fn': 'author_test'})\n"
    "    return {\n"
    "        'component_id': 'comp-foo',\n"
    "        'criterion_id': 'AC-FOO-001',\n"
    "        'model': model,\n"
    "        'seed': seed,\n"
    "        'prompt_version': 'v1',\n"
    "        'cache_hit': False,\n"
    "        'file': {'path': 'verification/foo/generated-test/test_ac_foo_001.py',\n"
    "                 'content': 'def test_x():\\n    pass\\n'},\n"
    "        'model_call_error': None,\n"
    "        'repair_attempts': 0,\n"
    "        'probe_findings': [],\n"
    "    }\n"
)

_LLM_ENDPOINT = (
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    _log({'fn': 'complete'})\n"
    "    return {'text': 'pass', 'model': model, 'backend': 'mock', 'model_call_error': None}\n"
)

_LLM_VISION = (
    "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
    "                         claude_command='claude', backend=None):\n"
    "    _log({'fn': 'complete_with_images'})\n"
    "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n"
)


def _write_module(repo_root, slug, body, log_path, extra=""):
    module_name = slug.replace("-", "_")
    directory = Path(repo_root) / "gen" / slug
    directory.mkdir(parents=True, exist_ok=True)
    source = "LOG = " + repr(str(log_path)) + "\n" + extra + _COMMON + body
    (directory / (module_name + ".py")).write_text(source, encoding="utf-8")


def _setup(tmp_path, outcomes):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _write_module(repo_root, "generator", _GENERATOR, log_path)
    _write_module(repo_root, "agentic-generator", _AGENTIC, log_path)
    _write_module(repo_root, "surface-checker", _SURFACE, log_path)
    _write_module(repo_root, "verifier-orchestrator", _VERIFY_TAIL, log_path,
                  extra="OUTCOMES = " + repr(list(outcomes)) + "\n")
    _write_module(repo_root, "test-author", _TEST_AUTHOR, log_path)
    _write_module(repo_root, "llm-endpoint", _LLM_ENDPOINT, log_path)
    _write_module(repo_root, "llm-vision", _LLM_VISION, log_path)
    return repo_root, log_path


def _calls(log_path, fn):
    if not Path(log_path).exists():
        return []
    entries = []
    for line in Path(log_path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            entry = json.loads(line)
            if entry["fn"] == fn:
                entries.append(entry)
    return entries


def _bundle():
    return {"component_id": COMPONENT_ID, "spec_bundle_hash": "sha256:bundle", "hint_code": None}


def test_always_failing_verify_stops_at_max_attempts(tmp_path):
    repo_root, log_path = _setup(tmp_path, ["fail"])

    result = generation_loop.run_attempts(
        COMPONENT_ID, _bundle(), repo_root, MODEL, max_attempts=2
    )

    assert len(_calls(log_path, "generate")) == 2
    assert field(result, "passed") is False
    assert field(result, "stop_reason") == "max_attempts"
    assert _calls(log_path, "commit_cache") == []


def test_fail_then_pass_in_single_mode_commits_second_result(tmp_path):
    repo_root, log_path = _setup(tmp_path, ["fail", "pass"])

    result = generation_loop.run_attempts(
        COMPONENT_ID, _bundle(), repo_root, MODEL, mode="single", max_attempts=3
    )

    assert len(_calls(log_path, "generate")) == 2
    assert field(result, "passed") is True
    assert field(result, "stop_reason") == "passed"

    commits = _calls(log_path, "commit_cache")
    assert len(commits) == 1
    assert commits[0]["hash"] == "sha256:gen-2"

    last_generation = field(result, "generation_result")
    assert field(last_generation, "spec_bundle_hash") == "sha256:gen-2"
    # The very object generate returned (second call) reached commit_cache.
    assert commits[0]["obj_id"] == id(last_generation)


def test_fail_then_pass_in_agentic_mode_never_commits(tmp_path):
    repo_root, log_path = _setup(tmp_path, ["fail", "pass"])

    generation_loop.run_attempts(
        COMPONENT_ID, _bundle(), repo_root, MODEL, mode="agentic", max_attempts=3
    )

    assert len(_calls(log_path, "generate_agentic")) == 2
    assert _calls(log_path, "generate") == []
    assert _calls(log_path, "commit_cache") == []