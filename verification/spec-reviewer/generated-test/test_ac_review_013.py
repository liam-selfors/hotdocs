# hotdocs-criterion: sha256:ac63212c43ef8e49a5682a6f5846ac9d196178c6b18384f30e9a74f796825e86
import importlib.util
import json
import sys
from pathlib import Path

import spec_reviewer


GLOSSARY = "# Glossary\n\n- **Foo** — a test term.\n"

COMPONENT = (
    "---\n"
    "id: comp-foo\n"
    "title: Foo\n"
    "status: draft\n"
    "owners: [team-a]\n"
    "sealed: true\n"
    "source_path: legacy/foo/\n"
    "depends_on: []\n"
    "---\n"
    "\n"
    "# Foo\n"
    "\n"
    "## Purpose\n"
    "\n"
    "Foo doubles a number.\n"
)

REQ_LINE = "**R-FOO-001** — `foo(x)` MUST return `2 * x`."

CRITERION = (
    "# AC-FOO-001\n"
    "\n"
    "Covers: R-FOO-001\n"
    "Kind: generated-test\n"
    "\n"
    "```gherkin\n"
    "Given x = 2\n"
    "When foo(x) is called\n"
    "Then it returns 4\n"
    "```\n"
)

LIBRARY = "# Library\n\n```\nfoo(x: int) -> int\n```\n"

CONSTRAINTS = "# Constraints\n\nNone.\n"

REPLY = (
    '{"writable": false, "gaps": [{"kind": "guess", "missing": "m", '
    '"proposed_text": "p", "target_file": "t"}]}'
)

EXPECTED_GAPS = [
    {
        "criterion_id": "AC-FOO-001",
        "kind": "guess",
        "missing": "m",
        "proposed_text": "p",
        "target_file": "t",
    }
]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def _req_path(repo_root):
    return repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md"


def build_corpus(repo_root):
    _write(repo_root / "specs" / "glossary.md", GLOSSARY)
    base = repo_root / "specs" / "components" / "foo"
    _write(base / "component.md", COMPONENT)
    _write(_req_path(repo_root), "# R-FOO-001\n\n" + REQ_LINE + "\n")
    _write(base / "acceptance" / "AC-FOO-001.md", CRITERION)
    _write(base / "interface" / "library.md", LIBRARY)
    _write(base / "constraints.md", CONSTRAINTS)


def assert_lint_clean(repo_root):
    gen = next(p for p in Path(spec_reviewer.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def make_backend():
    prompts = []

    def backend(prompt, model, **params):
        prompts.append(prompt)
        if "AC-FOO-001" in prompt:
            text = REPLY
        else:
            text = '{"writable": true, "gaps": []}'
        return {"text": text, "model": model, "backend": "mock", "model_call_error": None}

    return backend, prompts


def count_foo(prompts):
    return sum(1 for p in prompts if "AC-FOO-001" in p)


def norm_gaps(gaps):
    out = []
    for g in gaps:
        out.append({k: field(g, k) for k in ("criterion_id", "kind", "missing", "proposed_text", "target_file")})
    return out


def test_verdict_is_cached_and_reused(tmp_path):
    repo_root = tmp_path / "repo"
    build_corpus(repo_root)
    assert_lint_clean(repo_root)
    backend, prompts = make_backend()

    r1 = spec_reviewer.check(["comp-foo"], repo_root, model="mock", llm_backend=backend)
    r2 = spec_reviewer.check(["comp-foo"], repo_root, model="mock", llm_backend=backend)

    assert count_foo(prompts) == 1

    for r in (r1, r2):
        assert norm_gaps(field(r, "gaps")) == EXPECTED_GAPS
        assert dict(field(r, "writable")) == {"AC-FOO-001": False}

    assert list(field(r1, "cached")) == []
    assert list(field(r2, "cached")) == ["AC-FOO-001"]

    cache_file = repo_root / ".hotdocs" / "spec-check" / "AC-FOO-001.json"
    assert cache_file.is_file()
    data = json.loads(cache_file.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    assert data["model"] == "mock"
    assert data["writable"] is False
    assert isinstance(data["key"], str)
    assert data["key"].startswith("sha256:")


def test_changed_requirement_asks_again(tmp_path):
    repo_root = tmp_path / "repo"
    build_corpus(repo_root)
    assert_lint_clean(repo_root)
    backend, prompts = make_backend()

    spec_reviewer.check(["comp-foo"], repo_root, model="mock", llm_backend=backend)

    _write(_req_path(repo_root), "# R-FOO-001\n\n" + REQ_LINE + " The result is an integer.\n")
    assert_lint_clean(repo_root)

    spec_reviewer.check(["comp-foo"], repo_root, model="mock", llm_backend=backend)

    assert count_foo(prompts) == 2


def test_fresh_ignores_cache(tmp_path):
    repo_root = tmp_path / "repo"
    build_corpus(repo_root)
    assert_lint_clean(repo_root)
    backend, prompts = make_backend()

    spec_reviewer.check(["comp-foo"], repo_root, model="mock", llm_backend=backend)
    r2 = spec_reviewer.check(["comp-foo"], repo_root, model="mock", llm_backend=backend, fresh=True)

    assert count_foo(prompts) == 2
    assert list(field(r2, "cached")) == []