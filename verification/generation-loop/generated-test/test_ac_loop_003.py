# hotdocs-criterion: sha256:42b4b1ab7d4ac14ce518ead769de35851d85680353230a0ab9166efab552bdc4
# Test for AC-LOOP-003 (R-LOOP-003): retry feedback accumulation across attempts.
import json
from pathlib import Path

import generation_loop


COMPONENT_ID = "comp-widget"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _report(overall, criteria):
    return {
        "component_id": COMPONENT_ID,
        "criteria": criteria,
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "overall": overall,
    }


def _plant_stand_ins(repo_root, logs):
    gen = repo_root / "gen"

    generator_src = (
        "import json\n"
        "LOG = " + repr(str(logs / "generate.log")) + "\n"
        "COMMIT_LOG = " + repr(str(logs / "commit_cache.log")) + "\n"
        "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    entry = {\n"
        "        'bundle': repr(bundle),\n"
        "        'model': model,\n"
        "        'feedback': retry_feedback,\n"
        "        'repo_root': str(repo_root),\n"
        "        'llm_backend': repr(llm_backend),\n"
        "    }\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry, default=repr) + '\\n')\n"
        "    return {\n"
        "        'component_id': " + repr(COMPONENT_ID) + ",\n"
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
        "    with open(COMMIT_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('commit\\n')\n"
        "    return None\n"
    )
    _write(gen / "generator" / "generator.py", generator_src)

    agentic_src = (
        "import json\n"
        "LOG = " + repr(str(logs / "generate_agentic.log")) + "\n"
        "\n"
        "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        "                     wall_seconds=1800.0, claude_command='claude'):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'feedback': retry_feedback}, default=repr) + '\\n')\n"
        "    return {\n"
        "        'component_id': " + repr(COMPONENT_ID) + ",\n"
        "        'spec_bundle_hash': 'sha256:h',\n"
        "        'model': 'm',\n"
        "        'prompt_version': 'v1',\n"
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
    _write(gen / "agentic-generator" / "agentic_generator.py", agentic_src)

    surface_src = (
        "import json\n"
        "LOG = " + repr(str(logs / "check_surface.log")) + "\n"
        "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'component_id': component_id}) + '\\n')\n"
        "    return {'ok': True, 'findings': []}\n"
    )
    _write(gen / "surface-checker" / "surface_checker.py", surface_src)

    reports = [
        _report("fail", [
            {"id": "AC-W-3", "covers": "R-W-3", "kind": "generated-test",
             "result": "fail", "failure_origin": "implementation",
             "failure_detail": None},
            {"id": "AC-W-1", "covers": "R-W-1", "kind": "generated-test",
             "result": "fail", "failure_origin": "test",
             "failure_detail": None},
            {"id": "AC-W-2", "covers": "R-W-2", "kind": "generated-test",
             "result": "pass"},
        ]),
        _report("fail", [
            {"id": "AC-W-2", "covers": "R-W-2", "kind": "generated-test",
             "result": "fail", "failure_origin": "implementation",
             "failure_detail": {"message": "secret detail"}},
        ]),
        _report("pass", []),
    ]

    verify_src = (
        "import json\n"
        "LOG = " + repr(str(logs / "verify.log")) + "\n"
        "REPORTS = " + repr(reports) + "\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    try:\n"
        "        with open(LOG, 'r', encoding='utf-8') as fh:\n"
        "            n = len([line for line in fh if line.strip()])\n"
        "    except FileNotFoundError:\n"
        "        n = 0\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'component_id': component_id}) + '\\n')\n"
        "    index = n if n < len(REPORTS) else len(REPORTS) - 1\n"
        "    report = dict(REPORTS[index])\n"
        "    report['component_id'] = component_id\n"
        "    return report\n"
    )
    _write(gen / "verifier-orchestrator" / "verifier_orchestrator.py", verify_src)

    author_src = (
        "LOG = " + repr(str(logs / "author_test.log")) + "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('author\\n')\n"
        "    return {'authored': True}\n"
    )
    _write(gen / "test-author" / "test_author.py", author_src)

    endpoint_src = (
        "LOG = " + repr(str(logs / "complete.log")) + "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('complete\\n')\n"
        "    return {'text': 'pass', 'model': 'm', 'backend': 'injected', 'model_call_error': None}\n"
    )
    _write(gen / "llm-endpoint" / "llm_endpoint.py", endpoint_src)

    vision_src = (
        "LOG = " + repr(str(logs / "complete_with_images.log")) + "\n"
        "\n"
        "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        "                         claude_command='claude', backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('vision\\n')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n"
    )
    _write(gen / "llm-vision" / "llm_vision.py", vision_src)


def test_ac_loop_003_feedback_accumulates_ids_and_never_details(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    _plant_stand_ins(repo_root, logs)

    result = generation_loop.run_attempts(
        COMPONENT_ID,
        {"component_id": COMPONENT_ID},
        repo_root,
        "m",
        retry_feedback=["R-W-9", "R-W-9"],
    )

    log_text = (logs / "generate.log").read_text(encoding="utf-8")
    entries = [json.loads(line) for line in log_text.splitlines() if line.strip()]
    feedbacks = [entry["feedback"] for entry in entries]
    assert feedbacks == [
        ["R-W-9"],
        ["R-W-3", "R-W-9"],
        ["R-W-2", "R-W-3", "R-W-9"],
    ]

    attempts = field(result, "attempts")
    failed = [field(attempt, "failed_requirements") for attempt in attempts]
    assert failed == [["R-W-3"], ["R-W-2"], []]

    assert "secret detail" not in log_text
    for entry in entries:
        assert "secret detail" not in json.dumps(entry, default=repr)