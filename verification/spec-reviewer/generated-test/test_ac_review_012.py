# hotdocs-criterion: sha256:0c87bf386a2af172390cb64278abd9c62ef8342946c654de1459719ab268a4d2
import importlib.util
import json
import sys
from pathlib import Path

import spec_reviewer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


FENCE = "`" * 3

GLOSSARY = "# Glossary\n" + "\n" + "- **Foo** — a test term.\n"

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

REQUIREMENT = (
    "# R-FOO-001\n"
    "\n"
    "**R-FOO-001** — `foo(x)` MUST return `2 * x`.\n"
)


def criterion(cid):
    return (
        "# " + cid + "\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        + FENCE + "gherkin\n"
        "Given x = 2\n"
        "When foo(x) is called\n"
        "Then it returns 4\n"
        + FENCE + "\n"
    )


LIBRARY = (
    "# Library\n"
    "\n"
    + FENCE + "\n"
    "foo(x: int) -> int\n"
    + FENCE + "\n"
)

CONSTRAINTS = "# Constraints\n" + "\n" + "None.\n"


def build_corpus(repo_root):
    write(repo_root / "specs" / "glossary.md", GLOSSARY)
    comp = repo_root / "specs" / "components" / "foo"
    write(comp / "component.md", COMPONENT)
    write(comp / "requirements" / "R-FOO-001.md", REQUIREMENT)
    write(comp / "acceptance" / "AC-FOO-001.md", criterion("AC-FOO-001"))
    write(comp / "acceptance" / "AC-FOO-002.md", criterion("AC-FOO-002"))
    write(comp / "interface" / "library.md", LIBRARY)
    write(comp / "constraints.md", CONSTRAINTS)


def plant_endpoint(repo_root, log_path):
    error_reply = {
        "category": "auth",
        "message": "claude command failed (auth)",
    }
    ok_text = '{"conflicts": false, "rationale": "ok"}'
    source = (
        "import json\n"
        "\n"
        "PROMPTS = []\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    PROMPTS.append(prompt)\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(prompt) + '\\n')\n"
        "    if " + repr("AC-FOO-") + " in prompt:\n"
        "        return {'text': None, 'model': model, 'backend': 'mock',\n"
        "                'model_call_error': dict(" + repr(error_reply) + ")}\n"
        "    return {'text': " + repr(ok_text) + ", 'model': model,\n"
        "            'backend': 'mock', 'model_call_error': None}\n"
    )
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", source)


def read_prompts(log_path):
    if not log_path.is_file():
        return []
    return [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def lint_clean(repo_root):
    gen = next(p for p in Path(spec_reviewer.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec_linter = load_module(path, "spec_linter")
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def test_ac_review_012(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "prompts.log"

    build_corpus(repo_root)
    plant_endpoint(repo_root, log_path)
    lint_clean(repo_root)

    report = spec_reviewer.check(["comp-foo"], repo_root, model="mock")

    prompts = read_prompts(log_path)
    criterion_prompts = [p for p in prompts if "AC-FOO-" in p]
    assert len(criterion_prompts) == 1, prompts

    findings = list(field(report, "findings"))
    errors = [f for f in findings if field(f, "kind") == "model_call_error"]
    assert len(errors) == 1, findings
    err = errors[0]
    assert field(err, "criterion_id") == "AC-FOO-001"
    assert field(err, "token") == ""
    assert field(err, "message") == (
        "the model could not be called (auth): claude command failed (auth)"
    )

    assert not any(field(f, "kind") == "model_unparseable" for f in findings), findings

    writable = dict(field(report, "writable"))
    assert writable == {"AC-FOO-001": None, "AC-FOO-002": None}

    code = spec_reviewer.main(
        ["comp-foo", "--model=mock", "--repo-root", str(repo_root)]
    )
    assert code == 1