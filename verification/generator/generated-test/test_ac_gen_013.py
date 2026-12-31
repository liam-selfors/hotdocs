# hotdocs-criterion: sha256:9dce2fa16bf52f0083b9eec07e8bf77e69389cf1fbef5bdfeb6924b383248506
"""AC-GEN-013: retry_feedback is its own distinctly labeled prompt section.

Covers R-GEN-012.
"""

import re
from pathlib import Path

import generator


MODEL = "anthropic:claude-sonnet-5"

PYTHON_ADAPTER = (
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


class Bundle(dict):
    """A SpecBundle stand-in readable both as a mapping and by attribute."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name)


def make_bundle():
    return Bundle(
        component_id="comp-widget-maker",
        spec_bundle_hash="sha256:" + "a" * 64,
        spec="Widget Maker makes widgets.\n\nR-FOO-003 the widget has a value.",
        interface="VALUE: int",
        constraints="No network access.",
        dependency_interfaces={},
        dependency_context={},
        dependency_usage={},
        vars={},
        glossary="- **Widget** a thing made.",
        hint_code=None,
        spec_bundle_parts={},
        indirect_code={},
        testing_hash="",
    )


def plant_repo(repo_root):
    adapter = Path(repo_root) / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True, exist_ok=True)
    adapter.write_text(PYTHON_ADAPTER, encoding="utf-8")


def make_mock(calls):
    def backend(prompt, model, **params):
        calls.append(prompt)
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        reply = (
            "-----BEGIN FILE " + nonce + ": widget_maker.py-----\n"
            + "VALUE = 1\n"
            + "-----END FILE " + nonce + "-----\n"
            + "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": reply, "model": model, "backend": "mock", "model_call_error": None}

    return backend


def section(prompt, heading):
    lines = prompt.split("\n")
    start = lines.index(heading) + 1
    end = next((i for i in range(start, len(lines)) if lines[i].startswith("## ")), len(lines))
    return "\n".join(lines[start:end]).rstrip("\n")


def sections_from_spec(prompt):
    """Ordered (heading, text) pairs from "## SPEC" to the end of the prompt."""
    lines = prompt.split("\n")
    start = lines.index("## SPEC")
    headings = [lines[i] for i in range(start, len(lines)) if lines[i].startswith("## ")]
    return [(h, section(prompt, h)) for h in headings]


def run_generate(tmp_path, name, retry_feedback):
    repo_root = tmp_path / name
    repo_root.mkdir()
    plant_repo(repo_root)
    calls = []
    if retry_feedback is None:
        result = generator.generate(
            make_bundle(), MODEL, repo_root=repo_root, llm_backend=make_mock(calls)
        )
    else:
        result = generator.generate(
            make_bundle(), MODEL, retry_feedback, repo_root=repo_root, llm_backend=make_mock(calls)
        )
    assert len(calls) == 1, "the mock model was not called exactly once"
    return calls[0], result


def test_single_rid_is_its_own_section(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)

    baseline_prompt, _ = run_generate(tmp_path, "baseline", None)
    prompt, result = run_generate(tmp_path, "retry", ["R-FOO-003"])

    assert "## RETRY_FEEDBACK" in prompt.split("\n")
    assert "## RETRY_FEEDBACK" not in baseline_prompt.split("\n")

    text = section(prompt, "## RETRY_FEEDBACK")
    dash_lines = [line for line in text.split("\n") if line.startswith("- ")]
    assert dash_lines == ["- R-FOO-003"]

    with_feedback = [
        (h, t) for (h, t) in sections_from_spec(prompt) if h != "## RETRY_FEEDBACK"
    ]
    assert with_feedback == sections_from_spec(baseline_prompt)

    assert field(result, "retry_feedback") == ["R-FOO-003"]


def test_rid_and_drift_line_in_given_order(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)

    drift = "interface drift: run(a) is documented, but gen/foo/foo.py defines run(a, b)"
    prompt, result = run_generate(tmp_path, "retry", ["R-FOO-003", drift])

    text = section(prompt, "## RETRY_FEEDBACK")
    lines = text.split("\n")
    assert lines[-2:] == ["- R-FOO-003", "- " + drift]

    assert field(result, "retry_feedback") == ["R-FOO-003", drift]