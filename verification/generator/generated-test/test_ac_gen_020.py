# hotdocs-criterion: sha256:1ea1a60a1e5ecab3260c8e97564d79703bd1b09515a7b579e2c756c36b1f2136
import re
from pathlib import Path

import generator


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


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _plant(repo_root):
    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True, exist_ok=True)
    adapter.write_text(PYTHON_ADAPTER, encoding="utf-8")
    comp = repo_root / "specs" / "components" / "widget-maker" / "component.md"
    comp.parent.mkdir(parents=True, exist_ok=True)
    comp.write_text(COMPONENT_MD, encoding="utf-8")


def _bundle():
    # Neutral bundle text: none of the words the assertion looks for.
    return {
        "component_id": "comp-widget-maker",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "spec": "# Widget Maker\n\nMakes widgets.",
        "interface": "make_widget(name: str) -> str",
        "constraints": "No network.",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {},
    }


def _windows(text, needles, radius=800):
    for needle in needles:
        for m in re.finditer(re.escape(needle), text):
            yield text[max(0, m.start() - radius): m.end() + radius]


def test_ac_gen_020_prompt_instructs_dual_access_for_dependency_values(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _plant(repo_root)

    log_path = tmp_path / "mock_calls.log"
    sent = []

    def mock_backend(prompt, model, **params):
        sent.append(prompt)
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("call\n")
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        text = (
            "-----BEGIN FILE " + nonce + ": widget_maker.py-----\n"
            + "def make_widget(name):\n"
            + "    return name\n"
            + "-----END FILE " + nonce + "-----\n"
            + "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": text, "model": model, "backend": "mock", "model_call_error": None}

    result = generator.generate(
        _bundle(), "mock-model", repo_root=repo_root, llm_backend=mock_backend
    )

    assert log_path.exists(), "mock model was never called"
    assert len(log_path.read_text(encoding="utf-8").splitlines()) >= 1
    assert sent, "mock model recorded no input"
    assert field(result, "cache_hit") is False

    prompt = sent[0]
    lower = prompt.lower()

    # The instruction mentions dependencies, dict-or-attribute access,
    # and the dependency's own top-level return value, together.
    assert "dependenc" in lower
    assert "dict" in lower
    assert "attr" in lower

    found = False
    for window in _windows(lower, ["top-level", "top level", "toplevel"]):
        if (
            "dict" in window
            and "attr" in window
            and "return" in window
            and "dependenc" in window
        ):
            found = True
            break
    assert found, (
        "prompt does not instruct dual dict-or-attribute access for a "
        "dependency's top-level return value"
    )

    # It forbids a bare attribute access on its own.
    forbids = False
    for window in _windows(lower, ["dict"]):
        if "attr" in window and ("never" in window or "not" in window) and (
            "bare" in window or ".attr" in window or "alone" in window or "only" in window
        ):
            forbids = True
            break
    assert forbids, "prompt does not forbid bare attribute access alone"