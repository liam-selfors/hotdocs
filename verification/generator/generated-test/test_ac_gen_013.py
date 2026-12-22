# hotdocs-criterion: sha256:807fe53f40b7f4b2b3a4177bc9808932c8c440fa6d71b95e5465c99eda64c92c
"""AC-GEN-013: retry_feedback is its own labeled prompt section, holding only
the caller's entries as `- <entry>` lines, and the result echoes it (R-GEN-012)."""

import json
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
    "id: comp-foo\n"
    "title: Foo\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "depends_on: []\n"
    "sealed: false\n"
    "---\n"
    "\n"
    "# Foo\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def section(prompt, heading):
    lines = prompt.split("\n")
    start = lines.index(heading) + 1
    end = next((i for i in range(start, len(lines)) if lines[i].startswith("## ")), len(lines))
    return "\n".join(lines[start:end]).rstrip("\n")


class Bundle(dict):
    """A mapping with the SpecBundle fields, also readable by attribute."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name)


def make_bundle():
    return Bundle(
        component_id="comp-foo",
        spec_bundle_hash="sha256:" + "ab" * 32,
        spec="# Foo\n\nFoo provides run(a), which returns a.",
        interface="# Library\n\nrun(a) -> object",
        constraints="# Constraints\n\nPure Python.",
        dependency_interfaces={},
        dependency_context={},
        dependency_usage={},
        vars={},
        glossary="# Glossary\n\n- **Foo** - the thing.",
        hint_code=None,
        spec_bundle_parts={},
    )


def make_repo(root):
    root.mkdir(parents=True, exist_ok=True)
    adapter = root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True, exist_ok=True)
    adapter.write_text(PYTHON_ADAPTER, encoding="utf-8")
    comp = root / "specs" / "components" / "foo" / "component.md"
    comp.parent.mkdir(parents=True, exist_ok=True)
    comp.write_text(COMPONENT_MD, encoding="utf-8")
    return root


def make_backend(log_path):
    def backend(prompt, model, **params):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(prompt) + "\n")
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        text = (
            "-----BEGIN FILE " + nonce + ": foo.py-----\n"
            "def run(a):\n"
            "    return a\n"
            "-----END FILE " + nonce + "-----\n"
            "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": text, "model": model, "backend": "mock", "model_call_error": None}

    return backend


def read_prompts(log_path):
    return [json.loads(line) for line in Path(log_path).read_text(encoding="utf-8").splitlines() if line]


def run_generate(tmp_path, name, retry_feedback):
    repo_root = make_repo(tmp_path / name)
    log_path = tmp_path / (name + "-prompts.log")
    result = generator.generate(
        make_bundle(),
        "mock-model",
        retry_feedback,
        repo_root=repo_root,
        llm_backend=make_backend(log_path),
    )
    prompts = read_prompts(log_path)
    assert len(prompts) == 1, "mock model should be called exactly once"
    return result, prompts[0]


@pytest.fixture(autouse=True)
def _env(monkeypatch, tmp_path):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    monkeypatch.chdir(tmp_path)


def assert_no_criterion_content(prompt):
    for line in prompt.split("\n"):
        stripped = line.strip()
        for keyword in ("Given ", "When ", "Then ", "And ", "Scenario:", "Feature:"):
            assert not stripped.startswith(keyword), "Gherkin-like line in prompt: " + repr(line)
    assert "```gherkin" not in prompt
    assert "rationale" not in prompt.lower()
    assert "expected:" not in prompt.lower()
    assert "actual:" not in prompt.lower()


def test_retry_feedback_single_rid_is_distinct_section(tmp_path):
    result, prompt = run_generate(tmp_path, "one", ["R-FOO-003"])

    lines = prompt.split("\n")
    assert lines.count("## RETRY_FEEDBACK") == 1
    text = section(prompt, "## RETRY_FEEDBACK")
    content = [ln for ln in text.split("\n") if ln.strip()]
    entry_lines = [ln for ln in content if ln.startswith("- ")]
    assert entry_lines == ["- R-FOO-003"]
    # One introductory sentence, then the single entry, nothing else.
    assert len(content) == 2
    assert not content[0].startswith("- ")
    assert content[-1] == "- R-FOO-003"

    # Never merged with the bundle's fields.
    for heading in ("## SPEC", "## INTERFACE", "## CONSTRAINTS", "## GLOSSARY"):
        assert heading in lines
        assert "R-FOO-003" not in section(prompt, heading)
    assert prompt.count("R-FOO-003") == 1

    assert_no_criterion_content(prompt)

    assert field(result, "retry_feedback") == ["R-FOO-003"]
    assert field(result, "model_call_error") is None
    assert field(result, "refused") is None


def test_retry_feedback_with_drift_line_printed_in_order(tmp_path):
    drift = "interface drift: run(a) is documented, but gen/foo/foo.py defines run(a, b)"
    result, prompt = run_generate(tmp_path, "two", ["R-FOO-003", drift])

    assert prompt.split("\n").count("## RETRY_FEEDBACK") == 1
    text = section(prompt, "## RETRY_FEEDBACK")
    content = [ln for ln in text.split("\n") if ln.strip()]
    assert content[-2:] == ["- R-FOO-003", "- " + drift]
    assert [ln for ln in content if ln.startswith("- ")] == ["- R-FOO-003", "- " + drift]

    assert field(result, "retry_feedback") == ["R-FOO-003", drift]