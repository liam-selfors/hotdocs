# hotdocs-criterion: sha256:a7c18563ccaa53aef40cc1f7510d2d4858a1e9b027127e20dd3be5d56b255472
import json
from pathlib import Path

import generation_loop


F1 = "run(a) is documented, but gen/widget/widget.py defines run(a, b)"
F2 = "run(a) is documented, but gen/widget/widget.py defines run(a, c)"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _report(overall, drift, findings, criteria):
    return {
        "component_id": "comp-widget",
        "criteria": criteria,
        "requirement_results": {},
        "interface_drift": drift,
        "interface_drift_findings": findings,
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 0,
        "mutation_killed": 0,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def _plant(repo_root, logs, reports):
    gen = repo_root / "gen"

    generator_src = (
        "import json\n"
        "LOG = " + repr(str(logs / "generate.log")) + "\n"
        "CACHE_LOG = " + repr(str(logs / "commit_cache.log")) + "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    recorded = None if retry_feedback is None else list(retry_feedback)\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(recorded) + '\\n')\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'spec_bundle_hash': 'sha256:0',\n"
        "        'model': model,\n"
        "        'prompt_version': 'v12',\n"
        "        'cache_hit': False,\n"
        "        'files': " + repr({"widget.py": "X = 1"}) + ",\n"
        "        'model_call_error': None,\n"
        "        'refused': None,\n"
        "        'retry_feedback': recorded,\n"
        "        'mode': 'single',\n"
        "        'transcript_sha256': None,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
        "def commit_cache(result, repo_root=None):\n"
        "    with open(CACHE_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('commit\\n')\n"
    )
    _write(gen / "generator" / "generator.py", generator_src)

    agentic_src = (
        "LOG = " + repr(str(logs / "agentic.log")) + "\n"
        "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        "                     wall_seconds=1800.0, claude_command='claude'):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('called\\n')\n"
        "    raise RuntimeError('agentic generator must not be called')\n"
    )
    _write(gen / "agentic-generator" / "agentic_generator.py", agentic_src)

    surface_src = (
        "LOG = " + repr(str(logs / "surface.log")) + "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(component_id + '\\n')\n"
        "    return {'ok': True, 'findings': []}\n"
    )
    _write(gen / "surface-checker" / "surface_checker.py", surface_src)

    verifier_src = (
        "import copy\n"
        "import os\n"
        "LOG = " + repr(str(logs / "verify.log")) + "\n"
        "REPORTS = " + repr(reports) + "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    count = 0\n"
        "    if os.path.exists(LOG):\n"
        "        with open(LOG, 'r', encoding='utf-8') as f:\n"
        "            count = len([line for line in f if line.strip()])\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(component_id + '\\n')\n"
        "    return copy.deepcopy(REPORTS[min(count, len(REPORTS) - 1)])\n"
    )
    _write(gen / "verifier-orchestrator" / "verifier_orchestrator.py", verifier_src)

    test_author_src = (
        "LOG = " + repr(str(logs / "test_author.log")) + "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('called\\n')\n"
        "    return {\n"
        "        'component_id': 'comp-widget', 'criterion_id': 'AC-W-1', 'model': model,\n"
        "        'seed': seed, 'prompt_version': 'v1', 'cache_hit': False,\n"
        "        'file': None, 'model_call_error': None, 'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )
    _write(gen / "test-author" / "test_author.py", test_author_src)

    endpoint_src = (
        "LOG = " + repr(str(logs / "llm_endpoint.log")) + "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('called\\n')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'stand-in', 'model_call_error': None}\n"
    )
    _write(gen / "llm-endpoint" / "llm_endpoint.py", endpoint_src)

    vision_src = (
        "LOG = " + repr(str(logs / "llm_vision.log")) + "\n"
        "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        "                         claude_command='claude', backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('called\\n')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n"
    )
    _write(gen / "llm-vision" / "llm_vision.py", vision_src)


def _feedback_calls(logs):
    path = logs / "generate.log"
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def test_drift_lines_follow_ids_and_are_not_carried(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()

    reports = [
        _report("fail", True, [F1], [
            {"id": "AC-W-1", "covers": "R-W-1", "result": "fail",
             "failure_origin": "implementation"},
        ]),
        _report("fail", True, [F2], [
            {"id": "AC-W-1", "covers": "R-W-1", "result": "pass"},
        ]),
        _report("pass", False, [], []),
    ]
    _plant(repo_root, logs, reports)

    bundle = {"component_id": "comp-widget"}
    result = generation_loop.run_attempts(
        "comp-widget", bundle, repo_root, "m", retry_feedback=["R-W-9"])

    calls = _feedback_calls(logs)
    expected = [
        ["R-W-9"],
        ["R-W-1", "R-W-9", "interface drift: " + F1],
        ["R-W-1", "R-W-9", "interface drift: " + F2],
    ]
    assert calls == expected

    attempts = field(result, "attempts")
    assert len(attempts) == 3
    for attempt, received in zip(attempts, calls):
        assert list(field(attempt, "retry_feedback")) == received

    assert [list(field(a, "failed_requirements")) for a in attempts] == [["R-W-1"], [], []]
    assert field(result, "passed") is True


def test_drift_only_feedback_without_caller_feedback(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()

    reports = [
        _report("fail", True, [F1, F2], []),
        _report("pass", False, [], []),
    ]
    _plant(repo_root, logs, reports)

    bundle = {"component_id": "comp-widget"}
    result = generation_loop.run_attempts("comp-widget", bundle, repo_root, "m")

    calls = _feedback_calls(logs)
    assert calls == [
        None,
        ["interface drift: " + F1, "interface drift: " + F2],
    ]
    assert field(result, "passed") is True