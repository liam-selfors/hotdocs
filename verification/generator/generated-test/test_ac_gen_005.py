# hotdocs-criterion: sha256:3d6ae47683628ac2bd48b31b47fcc2ad15204133645390c8595a92bc52c7cdab
"""AC-GEN-005: a cache hit on the R-GEN-005 key returns the cached result
and the mock model is never called."""

import hashlib
import json
import re
from pathlib import Path

import pytest

import generator


MODEL = "anthropic:claude-sonnet-5"
COMPONENT_ID = "comp-widget-maker"
SPEC_BUNDLE_HASH = "sha256:" + "a" * 64
CACHED_FILES = {"widget_maker.py": "VALUE = 1\n"}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def gate_inputs_hash(retry_feedback):
    text = json.dumps(sorted(retry_feedback or []), sort_keys=True)
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


PYTHON_ADAPTER = '''from pathlib import Path

KIND = "python"


def layout_errors(code_dir):
    return ["bad.py:1: SyntaxError: x"] if (Path(code_dir) / "bad.py").exists() else []


def provision(repo_root):
    return {"ok": True, "reason": "", "versions": {"python": "3.12"}, "lockfile_sha256": None, "interpreter": "/fake/python"}
'''


COMPONENT_MD = (
    "---\n"
    "id: comp-widget-maker\n"
    "title: Widget Maker\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "depends_on: []\n"
    "sealed: false\n"
    "---\n"
    "\n"
    "# Widget Maker\n"
)


CACHE_STANDIN_BODY = '''

@dataclass
class CacheKey:
    spec_bundle_hash: str
    gate_inputs_hash: str
    gate_version: str
    model_pin: str


@dataclass
class CachedResult:
    gate_type: str
    payload: dict
    stored_at: str


class Miss:
    def __eq__(self, other):
        return isinstance(other, Miss)

    def __hash__(self):
        return 0


def _field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def get(cache_key, *, repo_root=None):
    entry = {}
    for name in ("spec_bundle_hash", "gate_inputs_hash", "gate_version", "model_pin"):
        entry[name] = _field(cache_key, name)
    entry["repo_root"] = None if repo_root is None else str(repo_root)
    with open(GET_LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\\n")
    for name, value in EXPECTED.items():
        if entry[name] != value:
            return Miss()
    return CachedResult(
        gate_type="generator",
        payload={
            "component_id": COMPONENT_ID,
            "model": EXPECTED["model_pin"],
            "prompt_version": "v12",
            "files": dict(FILES),
        },
        stored_at="2026-01-01T00:00:00Z",
    )


def put(cache_key, result, *, repo_root=None):
    with open(PUT_LOG, "a", encoding="utf-8") as fh:
        fh.write("put\\n")


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
'''


def make_bundle():
    return {
        "component_id": COMPONENT_ID,
        "spec_bundle_hash": SPEC_BUNDLE_HASH,
        "spec": "# Widget Maker\n\nMakes widgets.",
        "interface": "VALUE: int",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {},
        "indirect_code": {},
        "testing_hash": "",
    }


@pytest.mark.parametrize("retry_feedback", [None, ["R-FOO-003", "R-FOO-001"]])
def test_cache_hit_returns_cached_result_without_model_call(tmp_path, retry_feedback):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    repo_root.mkdir()
    logs.mkdir()
    get_log = logs / "get.log"
    put_log = logs / "put.log"
    model_log = logs / "model.log"

    # Unsealed component, no assets.
    comp_dir = repo_root / "specs" / "components" / "widget-maker"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(COMPONENT_MD, encoding="utf-8")

    # Fake python adapter.
    kind_python = repo_root / "gen" / "kind-python"
    kind_python.mkdir(parents=True)
    (kind_python / "kind_python.py").write_text(PYTHON_ADAPTER, encoding="utf-8")

    expected_key = {
        "spec_bundle_hash": SPEC_BUNDLE_HASH,
        "gate_inputs_hash": gate_inputs_hash(retry_feedback),
        "gate_version": generator.GATE_VERSION,
        "model_pin": MODEL,
    }

    # cache-manager stand-in, pre-populated with a hit for the expected key.
    standin_src = (
        "from __future__ import annotations\n"
        "import json\n"
        "from dataclasses import dataclass\n"
        "from datetime import datetime, timezone\n"
        "\n"
        "GET_LOG = " + repr(str(get_log)) + "\n"
        "PUT_LOG = " + repr(str(put_log)) + "\n"
        "EXPECTED = " + repr(expected_key) + "\n"
        "FILES = " + repr(CACHED_FILES) + "\n"
        "COMPONENT_ID = " + repr(COMPONENT_ID) + "\n"
        + CACHE_STANDIN_BODY
    )
    cache_dir = repo_root / "gen" / "cache-manager"
    cache_dir.mkdir(parents=True)
    (cache_dir / "cache_manager.py").write_text(standin_src, encoding="utf-8")

    def mock_model(prompt, model, **params):
        with open(model_log, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        reply = (
            "-----BEGIN FILE " + nonce + ": widget_maker.py-----\n"
            "VALUE = 2\n"
            "-----END FILE " + nonce + "-----\n"
            "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": reply, "model": model, "backend": "mock", "model_call_error": None}

    result = generator.generate(
        make_bundle(),
        MODEL,
        retry_feedback,
        repo_root=repo_root,
        llm_backend=mock_model,
    )

    # The mock model is never called.
    assert not model_log.exists() or model_log.read_text(encoding="utf-8") == ""

    # The cache was consulted with the R-GEN-005 key, repo_root passed through.
    assert get_log.exists()
    entries = [json.loads(line) for line in get_log.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert entries, "cache_manager.get was never called"
    matching = [
        e for e in entries
        if all(e[name] == value for name, value in expected_key.items())
    ]
    assert matching, "no get call used the expected key: " + repr(entries)
    assert matching[0]["repo_root"] is not None
    assert Path(matching[0]["repo_root"]).resolve() == repo_root.resolve()

    # The cached result is returned.
    assert field(result, "cache_hit") is True
    assert field(result, "files") == CACHED_FILES
    assert field(result, "model_call_error") is None
    assert field(result, "refused") is None
    assert field(result, "component_id") == COMPONENT_ID