# hotdocs-criterion: sha256:17ccaf241bb7e2fe4370a37a471a68310dc411966eb9075fb089adcf21724b40
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write_module(repo_root, slug, module_name, source):
    d = Path(repo_root) / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module_name + ".py")).write_text(source, encoding="utf-8")


def read_log(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_loop_002(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    counter_path = tmp_path / "surface_count.txt"

    log_helper = (
        "import json\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "def _log(entry):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry) + '\\n')\n"
    )

    generator_src = (
        log_helper
        + "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    _log({'fn': 'generate', 'model': model, 'feedback': retry_feedback})\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
        "        'model': model,\n"
        "        'prompt_version': 'v12',\n"
        "        'cache_hit': False,\n"
        "        'files': " + repr({"widget.py": "X = 1"}) + ",\n"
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
        "    _log({'fn': 'commit_cache'})\n"
        "    return None\n"
    )
    write_module(repo_root, "generator", "generator", generator_src)

    surface_src = (
        log_helper
        + "import os\n"
        "COUNTER_PATH = " + repr(str(counter_path)) + "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    n = 0\n"
        "    if os.path.exists(COUNTER_PATH):\n"
        "        with open(COUNTER_PATH, encoding='utf-8') as fh:\n"
        "            n = int(fh.read().strip() or '0')\n"
        "    with open(COUNTER_PATH, 'w', encoding='utf-8') as fh:\n"
        "        fh.write(str(n + 1))\n"
        "    _log({'fn': 'check_surface', 'component_id': component_id, 'call': n + 1})\n"
        "    if n == 0:\n"
        "        return {'ok': False, 'findings': [{'kind': 'import_error', 'message': 'widget failed to import'}]}\n"
        "    return {'ok': True, 'findings': []}\n"
    )
    write_module(repo_root, "surface-checker", "surface_checker", surface_src)

    verifier_src = (
        log_helper
        + "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log({'fn': 'verify', 'component_id': component_id,\n"
        "          'judge_callable': callable(judge), 'test_author_callable': callable(test_author)})\n"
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
        "        'overall': 'pass',\n"
        "    }\n"
    )
    write_module(repo_root, "verifier-orchestrator", "verifier_orchestrator", verifier_src)

    bundle = {"component_id": "comp-widget", "spec_bundle_hash": "sha256:" + "0" * 64}

    result = generation_loop.run_attempts("comp-widget", bundle, repo_root, "m")

    attempts = list(field(result, "attempts"))
    assert len(attempts) == 2

    first, second = attempts
    assert field(first, "outcome") == "surface_failed"
    assert field(first, "surface_ok") is False
    assert field(first, "overall") is None

    assert field(second, "outcome") == "passed"
    assert field(second, "surface_ok") is True
    assert field(second, "overall") == "pass"

    calls = read_log(log_path)
    verify_calls = [c for c in calls if c["fn"] == "verify"]
    assert len(verify_calls) == 1
    assert verify_calls[0]["component_id"] == "comp-widget"
    assert verify_calls[0]["judge_callable"] is True
    assert verify_calls[0]["test_author_callable"] is True

    surface_calls = [c for c in calls if c["fn"] == "check_surface"]
    assert len(surface_calls) == 2