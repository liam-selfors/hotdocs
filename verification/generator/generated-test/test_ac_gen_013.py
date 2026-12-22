# hotdocs-criterion: sha256:b792380ffec0ddfb64d14da87562336bd075bf68164b4cb7434025956de067d8
import re
from pathlib import Path

import pytest

import generator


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

DRIFT = "interface drift: run(a) is documented, but gen/foo/foo.py defines run(a, b)"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def section(prompt, heading):
    lines = prompt.split("\n")
    start = lines.index(heading) + 1
    end = next((i for i in range(start, len(lines)) if lines[i].startswith("## ")), len(lines))
    return "\n".join(lines[start:end]).rstrip("\n")


class Bundle(dict):
    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name)


def make_bundle():
    return Bundle(
        component_id="comp-widget-maker",
        spec_bundle_hash="sha256:" + "ab" * 32,
        spec="The widget maker makes widgets.",
        interface="make_widget(name: str) -> dict",
        constraints="No network access.",
        dependency_interfaces={},
        dependency_context={},
        dependency_usage={},
        vars={},
        glossary="A widget is a small thing.",
        hint_code=None,
        spec_bundle_parts={},
    )


def make_repo(tmp_path):
    repo_root = tmp_path / "repo"
    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True)
    adapter.write_text(PYTHON_ADAPTER, encoding="utf-8")
    comp = repo_root / "specs" / "components" / "widget-maker" / "component.md"
    comp.parent.mkdir(parents=True)
    comp.write_text(COMPONENT_MD, encoding="utf-8")
    return repo_root


def make_mock(calls):
    def backend(prompt, model, **params):
        calls.append(prompt)
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        text = (
            "-----BEGIN FILE " + nonce + ": widget_maker.py-----\n"
            "def make_widget(name):\n"
            "    return dict(name=name)\n"
            "-----END FILE " + nonce + "-----\n"
            "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": text, "model": model, "backend": "mock", "model_call_error": None}

    return backend


@pytest.fixture(autouse=True)
def _no_remote_cache(monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)


def test_retry_feedback_single_rid_is_its_own_section(tmp_path):
    repo_root = make_repo(tmp_path)
    calls = []
    result = generator.generate(
        make_bundle(), "mock-model", ["R-FOO-003"],
        repo_root=repo_root, llm_backend=make_mock(calls),
    )

    assert len(calls) == 1
    prompt = calls[0]

    assert "## RETRY_FEEDBACK" in prompt.split("\n")
    fb = section(prompt, "## RETRY_FEEDBACK")
    entry_lines = [l for l in fb.split("\n") if l.startswith("- ")]
    assert entry_lines == ["- R-FOO-003"]
    assert fb.split("\n")[-1] == "- R-FOO-003"

    # Only within the retry feedback section, never merged into bundle fields.
    assert prompt.count("R-FOO-003") == 1
    assert "R-FOO-003" not in section(prompt, "## SPEC")

    # No criterion content anywhere.
    for line in prompt.split("\n"):
        s = line.strip()
        assert not s.startswith(("Given ", "When ", "Then ")), line
    assert "rationale" not in fb.lower()
    assert "expected" not in fb.lower()
    assert "actual" not in fb.lower()

    assert list(field(result, "retry_feedback")) == ["R-FOO-003"]


def test_retry_feedback_rid_and_drift_line_printed_in_order(tmp_path):
    repo_root = make_repo(tmp_path)
    calls = []
    feedback = ["R-FOO-003", DRIFT]
    result = generator.generate(
        make_bundle(), "mock-model", list(feedback),
        repo_root=repo_root, llm_backend=make_mock(calls),
    )

    assert len(calls) == 1
    prompt = calls[0]
    fb = section(prompt, "## RETRY_FEEDBACK")
    lines = fb.split("\n")
    assert lines[-2:] == ["- R-FOO-003", "- " + DRIFT]

    assert list(field(result, "retry_feedback")) == feedback