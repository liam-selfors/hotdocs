# hotdocs-criterion: sha256:ac45c8ed263cca6f70fca4edd631c7972632b939987258414064dc9999f5fe4f
import importlib.util
import json
import sys
from pathlib import Path

import spec_reviewer


GAP_REPLY = (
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


def as_dict(value):
    if isinstance(value, dict):
        return dict(value)
    return dict(vars(value))


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


REQ_LINE = "**R-FOO-001** \u2014 `foo(x)` MUST return `2 * x`."


def build_corpus(repo_root):
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n"
        "\n"
        "- **Foo** \u2014 a test term.\n",
    )
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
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
        "Foo doubles a number.\n",
    )
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n"
        "\n"
        + REQ_LINE
        + "\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given x = 2\n"
        "When foo(x) is called\n"
        "Then it returns 4\n"
        "```\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "foo(x: int) -> int\n"
        "```\n",
    )
    write(
        comp / "constraints.md",
        "# Constraints\n"
        "\n"
        "None.\n",
    )


def assert_lint_clean(repo_root):
    gen = next(p for p in Path(spec_reviewer.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def make_backend(prompts):
    def backend(prompt, model, **params):
        prompts.append(prompt)
        if "AC-FOO-001" in prompt:
            text = GAP_REPLY
        else:
            text = '{"conflicts": false, "rationale": "r"}'
        return {"text": text, "model": model, "backend": "mock", "model_call_error": None}

    return backend


def foo_prompt_count(prompts):
    return sum(1 for p in prompts if "AC-FOO-001" in p)


def check_report(report):
    gaps = [as_dict(g) for g in field(report, "gaps")]
    assert gaps == EXPECTED_GAPS
    assert dict(field(report, "writable")) == {"AC-FOO-001": False}


def test_verdict_is_cached_and_reused(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root)
    assert_lint_clean(repo_root)

    prompts = []
    backend = make_backend(prompts)

    first = spec_reviewer.check(["comp-foo"], repo_root, model="mock", llm_backend=backend)
    second = spec_reviewer.check(["comp-foo"], repo_root, model="mock", llm_backend=backend)

    assert foo_prompt_count(prompts) == 1

    check_report(first)
    check_report(second)
    assert list(field(first, "cached")) == []
    assert list(field(second, "cached")) == ["AC-FOO-001"]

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
    repo_root.mkdir()
    build_corpus(repo_root)
    assert_lint_clean(repo_root)

    prompts = []
    backend = make_backend(prompts)

    spec_reviewer.check(["comp-foo"], repo_root, model="mock", llm_backend=backend)

    req_path = repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md"
    write(
        req_path,
        "# R-FOO-001\n"
        "\n"
        + REQ_LINE
        + " It has no side effects.\n",
    )
    assert_lint_clean(repo_root)

    spec_reviewer.check(["comp-foo"], repo_root, model="mock", llm_backend=backend)

    assert foo_prompt_count(prompts) == 2


def test_fresh_ignores_cache(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root)
    assert_lint_clean(repo_root)

    prompts = []
    backend = make_backend(prompts)

    spec_reviewer.check(["comp-foo"], repo_root, model="mock", llm_backend=backend)
    second = spec_reviewer.check(
        ["comp-foo"], repo_root, model="mock", llm_backend=backend, fresh=True
    )

    assert foo_prompt_count(prompts) == 2
    assert list(field(second, "cached")) == []