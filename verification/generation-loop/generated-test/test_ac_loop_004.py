# hotdocs-criterion: sha256:31f8df99b30c12b720201b1481c21fe9bef63cb1f775975fa92cdb00f4dd89f8
import json
from pathlib import Path

import generation_loop


COMPONENT_ID = "comp-foo"
MODEL = "mock-model"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GENERATOR_BODY = '''
import json

RESULTS = []


def _log(entry):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\\n")


def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):
    n = len(RESULTS) + 1
    result = {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "model": model,
        "prompt_version": "v12",
        "cache_hit": False,
        "files": {"foo.py": "X = " + str(n) + "\\n"},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": retry_feedback,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }
    RESULTS.append(result)
    _log({"call": "generate", "n": n})
    return result


def commit_cache(result, repo_root=None):
    index = None
    for i, r in enumerate(RESULTS):
        if r is result:
            index = i + 1
    _log({"call": "commit_cache", "index": index})
    return None


def check_write_allowed(bundle, repo_root=None):
    return None


def render_prompt_sections(bundle, retry_feedback=None):
    return []


def write_files(component_id, files, repo_root=None):
    return None


def check_assets(component_id, files, repo_root=None):
    return (None, [])


def check_asset_environment(component_id, repo_root=None):
    return (None, [])


GATE_VERSION = "generator@3.2.0"
PROMPT_VERSION = "v12"
'''


AGENTIC_BODY = '''
import json

COUNT = [0]


def _log(entry):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\\n")


def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,
                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,
                     wall_seconds=1800.0, claude_command="claude"):
    COUNT[0] += 1
    n = COUNT[0]
    _log({"call": "generate_agentic", "n": n})
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "model": model,
        "prompt_version": "agent-v2",
        "cache_hit": False,
        "files": {"foo.py": "X = " + str(n) + "\\n"},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": retry_feedback,
        "mode": "agentic",
        "transcript_sha256": "a" * 64,
        "turns": 2,
        "tool_calls": 1,
        "isolation": "none",
    }


AGENT_PROMPT_VERSION = "agent-v2"
SANDBOX_EXEC = "/nonexistent/sandbox-exec"
BWRAP = "/nonexistent/bwrap"
'''


SURFACE_BODY = '''
import json


def _log(entry):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\\n")


def check_surface(component_id, repo_root, code_dir=None):
    _log({"call": "check_surface"})
    return {"ok": True, "findings": []}


GATE_VERSION = "surface-checker@1.2.0"
'''


VERIFIER_BODY = '''
import json

COUNT = [0]


def _log(entry):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\\n")


def verify(component_id, repo_root, judge=None, test_author=None):
    COUNT[0] += 1
    n = COUNT[0]
    overall = OVERALLS[min(n - 1, len(OVERALLS) - 1)]
    _log({"call": "verify", "n": n, "overall": overall})
    return {
        "component_id": component_id,
        "criteria": [],
        "requirement_results": {},
        "interface_drift": False,
        "mutation_score": None,
        "mutation_error": None,
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


GATE_VERSION = "verifier-orchestrator@4.0.0"
DEFAULT_TEST_TIMEOUT = 300.0
'''


TEST_AUTHOR_BODY = '''
import json


def _log(entry):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\\n")


def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):
    _log({"call": "author_test"})
    return {
        "component_id": "comp-foo",
        "criterion_id": "AC-FOO-001",
        "model": model,
        "seed": seed,
        "prompt_version": "v1",
        "cache_hit": False,
        "file": None,
        "model_call_error": {"category": "network", "message": "stand-in"},
        "repair_attempts": 0,
        "probe_findings": [],
    }


GATE_VERSION = "generated_test@3.0.0"
'''


ENDPOINT_BODY = '''
import json


def _log(entry):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\\n")


def complete(prompt, model, *, backend=None, **params):
    _log({"call": "complete"})
    return {"text": "pass", "model": model, "backend": "mock", "model_call_error": None}


DEFAULT_TIMEOUT_SECONDS = 600
'''


VISION_BODY = '''
import json


def _log(entry):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\\n")


def complete_with_images(prompt, images, model, *, repo_root=None,
                         claude_command="claude", backend=None):
    _log({"call": "complete_with_images"})
    return {"text": "pass", "model": model, "backend": "injected", "model_call_error": None}


SUPPORTED_PROVIDERS = ("anthropic", "openai", "openai-compatible", "claude-cli")
MAX_IMAGES = 8
MAX_IMAGE_BYTES = 5000000
'''


def write_stand_in(repo_root, slug, body, header):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(header + body, encoding="utf-8")


def build_repo(root, overalls):
    repo_root = root / "repo"
    repo_root.mkdir(parents=True)
    log = root / "calls.log"
    log.write_text("", encoding="utf-8")
    header = "LOG = " + repr(str(log)) + "\n"
    write_stand_in(repo_root, "generator", GENERATOR_BODY, header)
    write_stand_in(repo_root, "agentic-generator", AGENTIC_BODY, header)
    write_stand_in(repo_root, "surface-checker", SURFACE_BODY, header)
    write_stand_in(
        repo_root,
        "verifier-orchestrator",
        VERIFIER_BODY,
        header + "OVERALLS = " + repr(list(overalls)) + "\n",
    )
    write_stand_in(repo_root, "test-author", TEST_AUTHOR_BODY, header)
    write_stand_in(repo_root, "llm-endpoint", ENDPOINT_BODY, header)
    write_stand_in(repo_root, "llm-vision", VISION_BODY, header)
    return repo_root, log


def read_calls(log, name):
    entries = []
    for line in Path(log).read_text(encoding="utf-8").splitlines():
        if line.strip():
            entry = json.loads(line)
            if entry["call"] == name:
                entries.append(entry)
    return entries


def bundle():
    return {"component_id": COMPONENT_ID, "spec_bundle_hash": "sha256:" + "0" * 64,
            "hint_code": None}


def test_always_fail_stops_at_max_attempts(tmp_path):
    repo_root, log = build_repo(tmp_path / "a", ["fail"])

    result = generation_loop.run_attempts(
        COMPONENT_ID, bundle(), repo_root, MODEL, max_attempts=2
    )

    assert len(read_calls(log, "generate")) == 2
    assert field(result, "passed") is False
    assert field(result, "stop_reason") == "max_attempts"
    assert read_calls(log, "commit_cache") == []


def test_fail_then_pass_single_mode_commits_second_result(tmp_path):
    repo_root, log = build_repo(tmp_path / "b", ["fail", "pass"])

    result = generation_loop.run_attempts(
        COMPONENT_ID, bundle(), repo_root, MODEL, mode="single", max_attempts=3
    )

    assert len(read_calls(log, "generate")) == 2
    assert field(result, "passed") is True
    assert field(result, "stop_reason") == "passed"
    commits = read_calls(log, "commit_cache")
    assert len(commits) == 1
    assert commits[0]["index"] == 2
    gen_result = field(result, "generation_result")
    assert field(gen_result, "files") == {"foo.py": "X = 2\n"}


def test_fail_then_pass_agentic_mode_never_commits(tmp_path):
    repo_root, log = build_repo(tmp_path / "c", ["fail", "pass"])

    generation_loop.run_attempts(
        COMPONENT_ID, bundle(), repo_root, MODEL, mode="agentic"
    )

    assert len(read_calls(log, "generate_agentic")) == 2
    assert read_calls(log, "generate") == []
    assert read_calls(log, "commit_cache") == []