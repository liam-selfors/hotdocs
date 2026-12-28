# hotdocs-criterion: sha256:03c38825ec6e5e130994328449b1fc0872b336dfac175017ef58808414a75587
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FENCE = "```"

FOO_SOURCE = "def run():\n    return 1\n"


def bundle_for(criterion_id):
    return {
        "component_id": "comp-foo",
        "criterion_id": criterion_id,
        "covers": "R-FOO-" + criterion_id[-3:],
        "criterion_text": "criterion text " + criterion_id,
        "requirement_text": "requirement text",
        "interface": "interface text",
        "glossary": "glossary text",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }


def header_for(criterion_id):
    bundle = bundle_for(criterion_id)
    keys = ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    payload = json.dumps(
        {k: bundle[k] for k in keys},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


ASSEMBLER_SOURCE = (
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criterion_id': criterion_id,\n"
    "        'covers': 'R-FOO-' + criterion_id[-3:],\n"
    "        'criterion_text': 'criterion text ' + criterion_id,\n"
    "        'requirement_text': " + repr("requirement text") + ",\n"
    "        'interface': " + repr("interface text") + ",\n"
    "        'glossary': " + repr("glossary text") + ",\n"
    "        'dependency_interfaces': dict(),\n"
    "        'testing': " + repr("") + ",\n"
    "        'fixtures': dict(),\n"
    "    }\n"
)

PROBE_SOURCE = (
    "class _Report:\n"
    "    def __init__(self):\n"
    "        self.ok = True\n"
    "        self.findings = []\n"
    "\n"
    "    def to_dict(self):\n"
    "        return dict(ok=self.ok, findings=list(self.findings))\n"
    "\n"
    "\n"
    "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
    "    return _Report()\n"
)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root, screenshots):
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [tester]\n"
        "depends_on: []\n"
        "realizes: [P-FOO]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Returns one.\n",
    )
    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [tester]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
        "\n"
        "Foo returns one.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Foo** - a thing.\n")
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** - `run()` MUST return 1.\n",
    )
    write(
        comp / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n\n**R-FOO-002** - The screen MUST look bright.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n" + FENCE + "\nrun()\n" + FENCE + "\n\n`run()` returns 1.\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        + FENCE + "gherkin\n"
        "Given the foo module\n"
        "When run() is called\n"
        "Then it returns 1\n"
        + FENCE + "\n",
    )
    ac2 = "# AC-FOO-002\n\nCovers: R-FOO-002\nKind: llm-judge\n"
    if screenshots:
        ac2 += "Screenshots: AC-FOO-001\n"
    ac2 += (
        "\n"
        + FENCE + "gherkin\n"
        "Given the foo screen\n"
        "When it is shown\n"
        "Then it looks bright\n"
        + FENCE + "\n"
    )
    write(comp / "acceptance" / "AC-FOO-002.md", ac2)

    write(repo_root / "gen" / "foo" / "foo.py", FOO_SOURCE)
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        ASSEMBLER_SOURCE,
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)

    committed = (
        header_for("AC-FOO-001")
        + "\n"
        "import foo\n"
        "\n"
        "\n"
        "def test_run_returns_one():\n"
        "    assert foo.run() == 1\n"
    )
    write(
        repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py",
        committed,
    )
    assert (repo_root / "gen" / "foo" / "foo.py").read_text() == FOO_SOURCE


def make_judge(calls):
    def judge(bundle):
        calls.append(field(bundle, "criterion_id"))
        return {"result": "fail", "rationale": "too dark"}

    return judge


def criterion(report, cid):
    for c in field(report, "criteria"):
        if field(c, "id") == cid:
            return c
    raise AssertionError("no criterion " + cid + " in report")


def test_failed_screenshot_judgment_is_advisory(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, screenshots=True)
    calls = []

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=make_judge(calls))

    assert calls == ["AC-FOO-002"]
    c2 = criterion(report, "AC-FOO-002")
    assert field(c2, "result") == "fail"
    assert field(c2, "rationale") == "too dark"
    c1 = criterion(report, "AC-FOO-001")
    assert field(c1, "result") == "pass"
    assert field(report, "overall") == "pass"


def test_failed_plain_judgment_fails_overall(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, screenshots=False)
    calls = []

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=make_judge(calls))

    assert calls == ["AC-FOO-002"]
    assert field(criterion(report, "AC-FOO-002"), "result") == "fail"
    assert field(report, "overall") == "fail"