# hotdocs-criterion: sha256:2e202634aa21abaecd78e5a032bb44a3c19f413943e5437b1bac7618a402fe37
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
    "def _count(fn):\n"
    "    try:\n"
    "        with open(LOG, 'r', encoding='utf-8') as fh:\n"
    "            lines = [l for l in fh.read().splitlines() if l.strip()]\n"
    "    except FileNotFoundError:\n"
    "        return 0\n"
    "    return sum(1 for l in lines if json.loads(l)['fn'] == fn)\n"
    "\n"
)


def _gen_result_src(mode_value, fn_name):
    return (
        "    n = _count(" + repr(fn_name) + ") + 1\n"
        "    _log({'fn': " + repr(fn_name) + ", 'n': n, 'model': model,\n"
        "          'feedback': retry_feedback})\n"
        "    result = {\n"
        "        'component_id': 'comp-foo',\n"
        "        'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
        "        'model': model,\n"
        "        'prompt_version': 'v12',\n"
        "        'cache_hit': False,\n"
        "        'files': {'foo.py': '# generation ' + str(n) + '\\n'},\n"
        "        'model_call_error': None,\n"
        "        'refused': None,\n"
        "        'retry_feedback': retry_feedback,\n"
        "        'mode': " + repr(mode_value) + ",\n"
        "        'transcript_sha256': None,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
        "    _RETURNED.append(result)\n"
        "    return result\n"
    )


def write_standins(repo_root, log, overalls):
    gen = Path(repo_root) / "gen"
    header = "LOG = " + repr(str(log)) + "\n" + COMMON

    generator_src = (
        header
        + "GATE_VERSION = 'generator@3.2.0'\n"
        "PROMPT_VERSION = 'v12'\n"
        "_RETURNED = []\n"
        "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        + _gen_result_src("single", "generate")
        + "\n"
        "def commit_cache(result, repo_root=None):\n"
        "    identity = [i for i, r in enumerate(_RETURNED) if r is result]\n"
        "    files = result['files'] if isinstance(result, dict) else result.files\n"
        "    _log({'fn': 'commit_cache', 'identity': identity, 'files': dict(files)})\n"
        "    return None\n"
        "\n"
        "def check_write_allowed(bundle, repo_root=None):\n"
        "    return None\n"
        "\n"
        "def render_prompt_sections(bundle, retry_feedback=None):\n"
        "    return []\n"
        "\n"
        "def write_files(component_id, files, repo_root=None):\n"
        "    return None\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    return (None, [])\n"
        "\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    return (None, [])\n"
    )

    agentic_src = (
        header
        + "AGENT_PROMPT_VERSION = 'agent-v2'\n"
        "CONTAINER_ENGINES = ('/nonexistent/engine',)\n"
        "_RETURNED = []\n"
        "\n"
        "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        "                     wall_seconds=1800.0, claude_command='claude'):\n"
        + _gen_result_src("agentic", "generate_agentic")
    )

    surface_src = (
        header
        + "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log({'fn': 'check_surface', 'component_id': component_id})\n"
        "    return {'ok': True, 'findings': []}\n"
    )

    verifier_src = (
        header
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "OVERALLS = " + repr(list(overalls)) + "\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    n = _count('verify')\n"
        "    overall = OVERALLS[min(n, len(OVERALLS) - 1)]\n"
        "    _log({'fn': 'verify', 'n': n + 1, 'overall': overall})\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [],\n"
        "        'requirement_results': {},\n"
        "        'interface_drift': False,\n"
        "        'mutation_score': 0.92,\n"
        "        'mutation_error': None,\n"
        "        'mutation_threshold': 0.8,\n"
        "        'mutation_mutants': 25,\n"
        "        'mutation_killed': 23,\n"
        "        'mutation_survivors': [],\n"
        "        'assets': [],\n"
        "        'drivers': [],\n"
        "        'overall': overall,\n"
        "    }\n"
    )

    test_author_src = (
        header
        + "GATE_VERSION = 'generated_test@3.0.0'\n"
        "\n"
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

    endpoint_src = (
        header
        + "DEFAULT_TIMEOUT_SECONDS = 600\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    _log({'fn': 'complete'})\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'mock',\n"
        "            'model_call_error': None}\n"
    )

    vision_src = (
        header
        + "SUPPORTED_PROVIDERS = ('anthropic', 'openai', 'openai-compatible', 'claude-cli')\n"
        "MAX_IMAGES = 8\n"
        "MAX_IMAGE_BYTES = 5000000\n"
        "\n"
        "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        "                         claude_command='claude', backend=None):\n"
        "    _log({'fn': 'complete_with_images'})\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'injected',\n"
        "            'model_call_error': None}\n"
    )

    files = {
        ("generator", "generator.py"): generator_src,
        ("agentic-generator", "agentic_generator.py"): agentic_src,
        ("surface-checker", "surface_checker.py"): surface_src,
        ("verifier-orchestrator", "verifier_orchestrator.py"): verifier_src,
        ("test-author", "test_author.py"): test_author_src,
        ("llm-endpoint", "llm_endpoint.py"): endpoint_src,
        ("llm-vision", "llm_vision.py"): vision_src,
    }
    for (slug, name), src in files.items():
        d = gen / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / name).write_text(src, encoding="utf-8")


def read_log(log):
    log = Path(log)
    if not log.exists():
        return []
    return [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if l.strip()]


def calls(entries, fn):
    return [e for e in entries if e["fn"] == fn]


BUNDLE = {"component_id": "comp-foo", "spec_bundle_hash": "sha256:" + "0" * 64,
          "hint_code": None}


def test_always_failing_verify_stops_at_max_attempts(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    write_standins(repo_root, log, ["fail"])

    result = generation_loop.run_attempts(
        "comp-foo", BUNDLE, repo_root, "claude-sonnet-5", max_attempts=2
    )

    entries = read_log(log)
    assert len(calls(entries, "generate")) == 2
    assert field(result, "passed") is False
    assert field(result, "stop_reason") == "max_attempts"
    assert calls(entries, "commit_cache") == []


def test_fail_then_pass_commits_second_result_in_single_mode(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    write_standins(repo_root, log, ["fail", "pass"])

    result = generation_loop.run_attempts(
        "comp-foo", BUNDLE, repo_root, "claude-sonnet-5", mode="single", max_attempts=3
    )

    entries = read_log(log)
    assert len(calls(entries, "generate")) == 2
    assert field(result, "passed") is True
    assert field(result, "stop_reason") == "passed"

    commits = calls(entries, "commit_cache")
    assert len(commits) == 1
    # The very object the second generate call returned (index 1 of the stand-in's returns).
    assert commits[0]["identity"] == [1]
    assert commits[0]["files"] == {"foo.py": "# generation 2\n"}

    gen_result = field(result, "generation_result")
    assert dict(field(gen_result, "files")) == {"foo.py": "# generation 2\n"}


def test_agentic_mode_uses_generate_agentic_and_never_commits(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    write_standins(repo_root, log, ["fail", "pass"])

    generation_loop.run_attempts(
        "comp-foo", BUNDLE, repo_root, "claude-sonnet-5", mode="agentic"
    )

    entries = read_log(log)
    assert len(calls(entries, "generate_agentic")) == 2
    assert calls(entries, "generate") == []
    assert calls(entries, "commit_cache") == []