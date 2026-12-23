# hotdocs-criterion: sha256:049302b5b8eb3e33f0565438feb65058c1a3d0c5f01687f6f93430c4e01cdef4
import json
from pathlib import Path

import generation_loop


F1 = "run(a) is documented, but gen/widget/widget.py defines run(a, b)"
F2 = "run(a) is documented, but gen/widget/widget.py defines run(a, c)"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_report(overall, drift, findings, criteria):
    requirement_results = {}
    for c in criteria:
        requirement_results[c["covers"]] = c["result"]
    return {
        "component_id": "comp-widget",
        "criteria": criteria,
        "requirement_results": requirement_results,
        "interface_drift": drift,
        "interface_drift_findings": findings,
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 4,
        "mutation_killed": 4,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def write_module(repo_root, slug, source):
    module_name = slug.replace("-", "_")
    d = Path(repo_root) / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module_name + ".py")).write_text(source, encoding="utf-8")


def plant_stand_ins(repo_root, log_dir, reports):
    feedback_log = str(Path(log_dir) / "generate_feedback.log")
    verify_count = str(Path(log_dir) / "verify_count.txt")
    calls_log = str(Path(log_dir) / "calls.log")

    gen_src = (
        "import json\n"
        "LOG = " + repr(feedback_log) + "\n"
        "CALLS = " + repr(calls_log) + "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(retry_feedback) + '\\n')\n"
        "    with open(CALLS, 'a', encoding='utf-8') as f:\n"
        "        f.write('generate\\n')\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'spec_bundle_hash': 'sha256:0',\n"
        "        'model': model,\n"
        "        'prompt_version': 'v12',\n"
        "        'cache_hit': False,\n"
        "        'files': {'widget.py': 'X = 1'},\n"
        "        'model_call_error': None,\n"
        "        'refused': None,\n"
        "        'retry_feedback': list(retry_feedback) if retry_feedback is not None else None,\n"
        "        'mode': 'single',\n"
        "        'transcript_sha256': None,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
        "def commit_cache(result, repo_root=None):\n"
        "    with open(CALLS, 'a', encoding='utf-8') as f:\n"
        "        f.write('commit_cache\\n')\n"
        "    return None\n"
    )
    write_module(repo_root, "generator", gen_src)

    agentic_src = (
        "CALLS = " + repr(calls_log) + "\n"
        "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        "                     wall_seconds=1800.0, claude_command='claude'):\n"
        "    with open(CALLS, 'a', encoding='utf-8') as f:\n"
        "        f.write('generate_agentic\\n')\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'spec_bundle_hash': 'sha256:0',\n"
        "        'model': model,\n"
        "        'prompt_version': 'agent-v2',\n"
        "        'cache_hit': False,\n"
        "        'files': {'widget.py': 'X = 1'},\n"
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
    write_module(repo_root, "agentic-generator", agentic_src)

    surface_src = (
        "CALLS = " + repr(calls_log) + "\n"
        "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    with open(CALLS, 'a', encoding='utf-8') as f:\n"
        "        f.write('check_surface\\n')\n"
        "    return {'ok': True, 'findings': []}\n"
    )
    write_module(repo_root, "surface-checker", surface_src)

    verify_src = (
        "import os\n"
        "COUNT = " + repr(verify_count) + "\n"
        "CALLS = " + repr(calls_log) + "\n"
        "REPORTS = " + repr(reports) + "\n"
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    n = 0\n"
        "    if os.path.exists(COUNT):\n"
        "        with open(COUNT, encoding='utf-8') as f:\n"
        "            n = int(f.read().strip() or '0')\n"
        "    with open(COUNT, 'w', encoding='utf-8') as f:\n"
        "        f.write(str(n + 1))\n"
        "    with open(CALLS, 'a', encoding='utf-8') as f:\n"
        "        f.write('verify\\n')\n"
        "    return REPORTS[min(n, len(REPORTS) - 1)]\n"
    )
    write_module(repo_root, "verifier-orchestrator", verify_src)

    author_src = (
        "CALLS = " + repr(calls_log) + "\n"
        "GATE_VERSION = 'generated_test@3.0.0'\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(CALLS, 'a', encoding='utf-8') as f:\n"
        "        f.write('author_test\\n')\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'criterion_id': 'AC-W-1',\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': 'verification/widget/generated-test/test_ac_w_1.py', 'content': ''},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )
    write_module(repo_root, "test-author", author_src)

    endpoint_src = (
        "CALLS = " + repr(calls_log) + "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(CALLS, 'a', encoding='utf-8') as f:\n"
        "        f.write('complete\\n')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'stand-in', 'model_call_error': None}\n"
    )
    write_module(repo_root, "llm-endpoint", endpoint_src)

    vision_src = (
        "CALLS = " + repr(calls_log) + "\n"
        "SUPPORTED_PROVIDERS = ('anthropic', 'openai', 'openai-compatible', 'claude-cli')\n"
        "MAX_IMAGES = 8\n"
        "MAX_IMAGE_BYTES = 5000000\n"
        "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        "                         claude_command='claude', backend=None):\n"
        "    with open(CALLS, 'a', encoding='utf-8') as f:\n"
        "        f.write('complete_with_images\\n')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n"
    )
    write_module(repo_root, "llm-vision", vision_src)

    return Path(feedback_log)


def read_feedback(log_path):
    lines = [ln for ln in log_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return [json.loads(ln) for ln in lines]


def test_ac_loop_013_feedback_carries_ids_then_drift_lines(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()

    reports = [
        make_report("fail", True, [F1], [
            {"id": "AC-W-1", "covers": "R-W-1", "result": "fail",
             "failure_origin": "implementation"},
        ]),
        make_report("fail", True, [F2], [
            {"id": "AC-W-1", "covers": "R-W-1", "result": "pass"},
        ]),
        make_report("pass", False, [], [
            {"id": "AC-W-1", "covers": "R-W-1", "result": "pass"},
        ]),
    ]
    feedback_log = plant_stand_ins(repo_root, log_dir, reports)

    result = generation_loop.run_attempts(
        "comp-widget", {"component_id": "comp-widget"}, repo_root, "m",
        retry_feedback=["R-W-9"],
    )

    received = read_feedback(feedback_log)
    assert received == [
        ["R-W-9"],
        ["R-W-1", "R-W-9", "interface drift: " + F1],
        ["R-W-1", "R-W-9", "interface drift: " + F2],
    ]

    attempts = list(field(result, "attempts"))
    assert len(attempts) == 3
    for attempt, fb in zip(attempts, received):
        assert list(field(attempt, "retry_feedback")) == fb

    assert [list(field(a, "failed_requirements")) for a in attempts] == [["R-W-1"], [], []]
    assert field(result, "passed") is True


def test_ac_loop_013_drift_lines_only_without_caller_feedback(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()

    reports = [
        make_report("fail", True, [F1, F2], []),
        make_report("pass", False, [], [
            {"id": "AC-W-1", "covers": "R-W-1", "result": "pass"},
        ]),
    ]
    feedback_log = plant_stand_ins(repo_root, log_dir, reports)

    generation_loop.run_attempts(
        "comp-widget", {"component_id": "comp-widget"}, repo_root, "m",
    )

    received = read_feedback(feedback_log)
    assert received == [
        None,
        ["interface drift: " + F1, "interface drift: " + F2],
    ]