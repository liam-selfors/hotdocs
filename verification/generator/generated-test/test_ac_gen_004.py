# hotdocs-criterion: sha256:97868300a104c6b0480771532799ba728f09582b929c605250566ebd37894247
"""AC-GEN-004: the model identifier is an explicit parameter, passed through
to llm-endpoint unchanged, never a hardcoded default (R-GEN-004)."""

import re
from pathlib import Path

import generator


FAKE_PYTHON_ADAPTER = (
    "from pathlib import Path\n"
    "\n"
    "KIND = \"python\"\n"
    "\n"
    "\n"
    "def layout_errors(code_dir):\n"
    "    return [\"bad.py:1: SyntaxError: x\"] if (Path(code_dir) / \"bad.py\").exists() else []\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {\"python\": \"3.12\"}, \"lockfile_sha256\": None, \"interpreter\": \"/fake/python\"}\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_bundle():
    return {
        "component_id": "comp-widget-maker",
        "spec_bundle_hash": "sha256:" + "a" * 64,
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


def make_mock(log_path):
    def mock_backend(prompt, model, **params):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(model + "\n")
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        reply = (
            "-----BEGIN FILE " + nonce + ": widget_maker.py-----\n"
            + "VALUE = 1\n"
            + "-----END FILE " + nonce + "-----\n"
            + "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": reply, "model": model, "backend": "mock", "model_call_error": None}

    return mock_backend


def read_log(log_path):
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text(encoding="utf-8").split("\n") if line]


def test_ac_gen_004_model_identifier_passed_through(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)

    repo_root = tmp_path / "repo"
    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True)
    adapter.write_text(FAKE_PYTHON_ADAPTER, encoding="utf-8")

    log_path = tmp_path / "model_calls.log"
    backend = make_mock(log_path)

    model_one = "test-model-one"
    model_two = "test-model-two"

    result_one = generator.generate(
        make_bundle(), model_one, repo_root=repo_root, llm_backend=backend
    )
    calls_one = read_log(log_path)

    assert field(result_one, "cache_hit") is False
    assert field(result_one, "model_call_error") is None
    assert field(result_one, "refused") is None
    assert calls_one, "mock model was never called for the first generate"
    assert all(m == model_one for m in calls_one), calls_one

    result_two = generator.generate(
        make_bundle(), model_two, repo_root=repo_root, llm_backend=backend
    )
    calls_two = read_log(log_path)[len(calls_one):]

    assert field(result_two, "cache_hit") is False
    assert field(result_two, "model_call_error") is None
    assert field(result_two, "refused") is None
    assert calls_two, "mock model was never called for the second generate"
    assert all(m == model_two for m in calls_two), calls_two

    assert model_one not in calls_two
    assert model_two not in calls_one