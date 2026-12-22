# hotdocs-criterion: sha256:e9a10936eb789cca0c50b9b5f2835970afbec60f19523185a4c97d0bd46d13dc
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


CRITERION_TEXT = "Given foo\nWhen run() is invoked\nThen it returns 1"
REQUIREMENT_TEXT = "**R-FOO-001** - run MUST return 1."
INTERFACE_TEXT = "# Library\n\n```\nrun()\n```"
GLOSSARY_TEXT = "# Glossary"
TESTING_TEXT = ""


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def header_hex():
    bundle = {
        "criterion_text": CRITERION_TEXT,
        "requirement_text": REQUIREMENT_TEXT,
        "interface": INTERFACE_TEXT,
        "glossary": GLOSSARY_TEXT,
        "testing": TESTING_TEXT,
    }
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-' + criterion_id[-3:],\n"
        "        'criterion_text': " + repr(CRITERION_TEXT) + ",\n"
        "        'requirement_text': " + repr(REQUIREMENT_TEXT) + ",\n"
        "        'interface': " + repr(INTERFACE_TEXT) + ",\n"
        "        'glossary': " + repr(GLOSSARY_TEXT) + ",\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': " + repr(TESTING_TEXT) + ",\n"
        "    }\n"
    )


def probe_source():
    return (
        "class ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return ProbeReport()\n"
    )


def build_fixture(repo_root, screenshots):
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\nid: P-FOO\ntitle: Foo capability\nstatus: draft\nowners: [team]\n---\n\n# Foo capability\n",
    )
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\nid: comp-foo\ntitle: Foo\nstatus: draft\nowners: [team]\n"
        "depends_on: []\nrealizes: [P-FOO]\n---\n\n# Foo\n\nReturns one.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(comp / "interface" / "library.md", INTERFACE_TEXT + "\n")
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** - run MUST return 1.\n",
    )
    write(
        comp / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n\n**R-FOO-002** - the screen MUST be bright.\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n\n"
        "```gherkin\nGiven foo\nWhen run() is invoked\nThen it returns 1\n```\n",
    )
    ac2 = "# AC-FOO-002\n\nCovers: R-FOO-002\nKind: llm-judge\n"
    if screenshots:
        ac2 += "Screenshots: AC-FOO-001\n"
    ac2 += (
        "\n```gherkin\nGiven the screen\nWhen it is shown\nThen it is bright\n```\n"
    )
    write(comp / "acceptance" / "AC-FOO-002.md", ac2)

    write(repo_root / "gen" / "foo" / "foo.py", "def run():\n    return 1\n")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())

    committed = (
        "# hotdocs-criterion: sha256:" + header_hex() + "\n"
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


def make_judge(calls):
    def judge(bundle):
        calls.append(field(bundle, "criterion_id"))
        return {"result": "fail", "rationale": "too dark"}

    return judge


def criterion(report, cid):
    for c in field(report, "criteria"):
        if c["id"] == cid:
            return c
    raise AssertionError("no criterion " + cid)


def report_text(report):
    try:
        return json.dumps(report.to_dict(), indent=2, default=str)
    except Exception:
        return repr(report)


def test_failed_screenshot_judgment_is_advisory(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, screenshots=True)
    calls = []

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=make_judge(calls))

    assert calls == ["AC-FOO-002"], report_text(report)
    c2 = criterion(report, "AC-FOO-002")
    assert c2["result"] == "fail", report_text(report)
    assert c2["rationale"] == "too dark", report_text(report)
    assert criterion(report, "AC-FOO-001")["result"] == "pass", report_text(report)
    assert field(report, "overall") == "pass", report_text(report)


def test_failed_non_screenshot_judgment_fails_verdict(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, screenshots=False)
    calls = []

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=make_judge(calls))

    assert criterion(report, "AC-FOO-002")["result"] == "fail", report_text(report)
    assert field(report, "overall") == "fail", report_text(report)