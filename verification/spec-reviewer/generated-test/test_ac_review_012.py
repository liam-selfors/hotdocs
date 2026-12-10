# hotdocs-criterion: sha256:bd18b083719f550a99ef82b4e3f6f3161b93223a195e86be7ef6bf4de9cf24b6
import importlib.util
import json
import sys
from pathlib import Path

import spec_reviewer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


CRITERION_TEMPLATE_HEAD = "# "
CRITERION_TEMPLATE_BODY = (
    "\n"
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


def build_corpus(repo_root):
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n"
        "\n"
        "- **Foo** — a test term.\n",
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
        "**R-FOO-001** — `foo(x)` MUST return `2 * x`.\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        CRITERION_TEMPLATE_HEAD + "AC-FOO-001" + CRITERION_TEMPLATE_BODY,
    )
    write(
        comp / "acceptance" / "AC-FOO-002.md",
        CRITERION_TEMPLATE_HEAD + "AC-FOO-002" + CRITERION_TEMPLATE_BODY,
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


def write_fake_endpoint(repo_root, log_path):
    ok_text = '{"conflicts": false, "rationale": "ok"}'
    src = (
        "import json\n"
        "\n"
        "PROMPTS = []\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "OK_TEXT = " + repr(ok_text) + "\n"
        "AUTH_MESSAGE = " + repr("claude command failed (auth)") + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, backend=None, **params):\n"
        "    PROMPTS.append(prompt)\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(prompt) + '\\n')\n"
        "    if 'AC-FOO-' in prompt:\n"
        "        return {'text': None, 'model': model, 'backend': 'mock',\n"
        "                'model_call_error': {'category': 'auth', 'message': AUTH_MESSAGE}}\n"
        "    return {'text': OK_TEXT, 'model': model, 'backend': 'mock',\n"
        "            'model_call_error': None}\n"
    )
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", src)


def read_prompts(log_path):
    if not log_path.is_file():
        return []
    return [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_ac_review_012_model_call_error_stops_model_calls(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "prompts.log"
    build_corpus(repo_root)
    write_fake_endpoint(repo_root, log_path)

    gen = next(p for p in Path(spec_reviewer.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0

    report = spec_reviewer.check(["comp-foo"], repo_root, model="mock")

    prompts = read_prompts(log_path)
    foo_prompts = [p for p in prompts if "AC-FOO-" in p]
    assert len(foo_prompts) == 1, foo_prompts

    findings = list(field(report, "findings"))
    call_errors = [f for f in findings if field(f, "kind") == "model_call_error"]
    assert len(call_errors) == 1, findings
    err = call_errors[0]
    assert field(err, "criterion_id") == "AC-FOO-001"
    assert field(err, "token") == ""
    assert field(err, "message") == "the model could not be called (auth): claude command failed (auth)"

    assert not [f for f in findings if field(f, "kind") == "model_unparseable"], findings

    writable = field(report, "writable")
    assert dict(writable) == {"AC-FOO-001": None, "AC-FOO-002": None}

    code = spec_reviewer.main(["comp-foo", "--model=mock", "--repo-root", str(repo_root)])
    assert code == 1