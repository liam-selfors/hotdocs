# hotdocs-criterion: sha256:0b77ca9b84a9f7cd15ca84f301c1a3821f26909a1f80b5b5f3ea640a5766a1ba
import json
from pathlib import Path

import generation_loop


COMPONENT_ID = "comp-widget"
BUNDLE = {"component_id": "comp-widget"}
MODEL = "m"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write_module(repo_root, slug, module_name, source):
    directory = Path(repo_root) / "gen" / slug
    directory.mkdir(parents=True, exist_ok=True)
    (directory / (module_name + ".py")).write_text(source, encoding="utf-8")


def _log_prelude(log_path):
    return (
        "import json\n"
        "import os\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
        "\n"
        "def _calls(name):\n"
        "    if not os.path.exists(LOG):\n"
        "        return 0\n"
        "    n = 0\n"
        "    with open(LOG, encoding='utf-8') as f:\n"
        "        for line in f:\n"
        "            line = line.strip()\n"
        "            if line and json.loads(line).get('fn') == name:\n"
        "                n += 1\n"
        "    return n\n"
        "\n"
    )


def _generation_result_source():
    return (
        "def _make_result(bundle):\n"
        "    return {\n"
        "        'component_id': bundle['component_id'],\n"
        "        'spec_bundle_hash': 'sha256:h',\n"
        "        'model': 'm',\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'files': {'widget.py': 'X = 1'},\n"
        "        'model_call_error': None,\n"
        "        'refused': None,\n"
        "        'retry_feedback': None,\n"
        "        'mode': 'single',\n"
        "        'transcript_sha256': None,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
        "\n"
    )


def _plant_stand_ins(repo_root, log_path, verify_sequence):
    prelude = _log_prelude(log_path)

    generator_src = (
        prelude
        + _generation_result_source()
        + "_RETURNED = []\n"
        "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    result = _make_result(bundle)\n"
        "    _RETURNED.append(result)\n"
        "    _log({'fn': 'generate', 'n': len(_RETURNED), 'obj_id': id(result),\n"
        "          'feedback': retry_feedback})\n"
        "    return result\n"
        "\n"
        "def commit_cache(result, repo_root=None):\n"
        "    index = None\n"
        "    for i, r in enumerate(_RETURNED):\n"
        "        if r is result:\n"
        "            index = i\n"
        "    _log({'fn': 'commit_cache', 'index': index, 'obj_id': id(result)})\n"
        "    return None\n"
    )
    _write_module(repo_root, "generator", "generator", generator_src)

    agentic_src = (
        prelude
        + _generation_result_source()
        + "_RETURNED = []\n"
        "\n"
        "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        "                     wall_seconds=1800.0, claude_command='claude'):\n"
        "    result = _make_result(bundle)\n"
        "    _RETURNED.append(result)\n"
        "    _log({'fn': 'generate_agentic', 'n': len(_RETURNED), 'obj_id': id(result)})\n"
        "    return result\n"
    )
    _write_module(repo_root, "agentic-generator", "agentic_generator", agentic_src)

    surface_src = (
        prelude
        + "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log({'fn': 'check_surface', 'component_id': component_id})\n"
        "    return {'ok': True, 'findings': []}\n"
    )
    _write_module(repo_root, "surface-checker", "surface_checker", surface_src)

    verify_src = (
        prelude
        + "SEQ = " + repr(list(verify_sequence)) + "\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    n = _calls('verify')\n"
        "    overall = SEQ[min(n, len(SEQ) - 1)]\n"
        "    _log({'fn': 'verify', 'component_id': component_id, 'overall': overall})\n"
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
        "        'overall': overall,\n"
        "    }\n"
    )
    _write_module(repo_root, "verifier-orchestrator", "verifier_orchestrator", verify_src)

    author_src = (
        prelude
        + "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    _log({'fn': 'author_test'})\n"
        "    return {'component_id': 'comp-widget', 'criterion_id': 'AC-W-1', 'model': 'm',\n"
        "            'seed': seed, 'prompt_version': 'v1', 'cache_hit': False,\n"
        "            'file': {'path': 'verification/widget/generated-test/test_ac_w_1.py',\n"
        "                     'content': 'x = 1\\n'},\n"
        "            'model_call_error': None, 'repair_attempts': 0, 'probe_findings': []}\n"
    )
    _write_module(repo_root, "test-author", "test_author", author_src)

    endpoint_src = (
        prelude
        + "def complete(prompt, model, *, backend=None, **params):\n"
        "    _log({'fn': 'complete'})\n"
        "    return {'text': 'pass', 'model': 'm', 'backend': 'injected', 'model_call_error': None}\n"
    )
    _write_module(repo_root, "llm-endpoint", "llm_endpoint", endpoint_src)

    vision_src = (
        prelude
        + "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        "                         claude_command='claude', backend=None):\n"
        "    _log({'fn': 'complete_with_images'})\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'injected',\n"
        "            'model_call_error': None}\n"
    )
    _write_module(repo_root, "llm-vision", "llm_vision", vision_src)


def _read_log(log_path):
    path = Path(log_path)
    if not path.exists():
        return []
    entries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            entries.append(json.loads(line))
    return entries


def _calls(entries, name):
    return [e for e in entries if e.get("fn") == name]


def _setup(tmp_path, verify_sequence):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _plant_stand_ins(repo_root, log_path, verify_sequence)
    return repo_root, log_path


def test_always_failing_verify_stops_at_max_attempts(tmp_path):
    repo_root, log_path = _setup(tmp_path, ["fail"])

    result = generation_loop.run_attempts(
        COMPONENT_ID, BUNDLE, repo_root, MODEL, max_attempts=2
    )

    entries = _read_log(log_path)
    assert len(_calls(entries, "generate")) == 2
    assert field(result, "passed") is False
    assert field(result, "stop_reason") == "max_attempts"
    assert _calls(entries, "commit_cache") == []
    assert _calls(entries, "generate_agentic") == []


def test_fail_then_pass_single_mode_commits_second_result(tmp_path):
    repo_root, log_path = _setup(tmp_path, ["fail", "pass"])

    result = generation_loop.run_attempts(
        COMPONENT_ID, BUNDLE, repo_root, MODEL, mode="single", max_attempts=3
    )

    entries = _read_log(log_path)
    generate_calls = _calls(entries, "generate")
    assert len(generate_calls) == 2
    assert field(result, "passed") is True
    assert field(result, "stop_reason") == "passed"

    commit_calls = _calls(entries, "commit_cache")
    assert len(commit_calls) == 1
    # The very object the second generate call returned.
    assert commit_calls[0]["index"] == 1
    assert commit_calls[0]["obj_id"] == generate_calls[1]["obj_id"]

    generation_result = field(result, "generation_result")
    assert id(generation_result) == commit_calls[0]["obj_id"]


def test_fail_then_pass_agentic_mode_never_commits(tmp_path):
    repo_root, log_path = _setup(tmp_path, ["fail", "pass"])

    result = generation_loop.run_attempts(
        COMPONENT_ID, BUNDLE, repo_root, MODEL, mode="agentic"
    )

    entries = _read_log(log_path)
    assert len(_calls(entries, "generate_agentic")) == 2
    assert _calls(entries, "generate") == []
    assert _calls(entries, "commit_cache") == []
    assert field(result, "passed") is True
    assert field(result, "stop_reason") == "passed"