# hotdocs-criterion: sha256:f5786be5a51fa8da7a36543fc815b7ff5ebf0c7fe1b0233b13ed670c4ec7fc2e
"""AC-GEN-012 (covers R-GEN-011): a hanging model call ends at the SDK's own
default timeout with model_call_error set, after exactly one attempt; the
generator never retries the llm-endpoint call itself."""

import threading
import time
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


def _plant_repo(repo_root):
    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True, exist_ok=True)
    adapter.write_text(FAKE_PYTHON_ADAPTER, encoding="utf-8")
    comp = repo_root / "specs" / "components" / "widget-maker" / "component.md"
    comp.parent.mkdir(parents=True, exist_ok=True)
    comp.write_text(
        "---\n"
        "id: comp-widget-maker\n"
        "title: Widget Maker\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Widget Maker\n",
        encoding="utf-8",
    )


def _bundle():
    return {
        "component_id": "comp-widget-maker",
        "spec_bundle_hash": "sha256:" + "a1" * 32,
        "spec": "# Widget Maker\n\nMakes widgets.",
        "interface": "make_widget() -> str",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {},
    }


def test_ac_gen_012_hang_times_out_once_without_retry(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _plant_repo(repo_root)

    call_log = tmp_path / "calls.log"

    def hanging_backend(prompt, model, **params):
        # One line per call attempt, recorded before the "hang".
        with open(call_log, "a", encoding="utf-8") as fh:
            fh.write("call\n")
        # The model never answers; the SDK's own default timeout is what
        # ends the wait, reported as a timeout model_call_error. The wait is
        # shortened here so the test itself stays bounded.
        time.sleep(0.5)
        return {
            "text": None,
            "model": model,
            "backend": "mock",
            "model_call_error": {"category": "timeout", "message": "request timed out"},
        }

    outcome = {}

    def run():
        try:
            outcome["result"] = generator.generate(
                _bundle(),
                "claude-sonnet-5",
                None,
                repo_root=repo_root,
                llm_backend=hanging_backend,
            )
        except BaseException as exc:  # surfaced below
            outcome["error"] = exc

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    worker.join(timeout=120)

    assert not worker.is_alive(), "generate did not complete: unbounded hang"
    assert "error" not in outcome, "generate raised: " + repr(outcome.get("error"))

    result = outcome["result"]
    error = field(result, "model_call_error")
    assert error is not None
    assert field(result, "cache_hit") is False
    assert field(result, "files") == {}
    assert field(result, "refused") is None

    assert call_log.exists(), "the mock model was never called"
    calls = [line for line in call_log.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(calls) == 1, "expected exactly one call attempt, got " + repr(len(calls))