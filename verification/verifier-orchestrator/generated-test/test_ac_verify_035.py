# hotdocs-criterion: sha256:17adb5e8c3dbfe39bab953852831489333f7e0f7921a701f09eb353a38b04ce8
"""AC-VERIFY-035: a failed screenshot judgment is advisory (R-VERIFY-005).

A failed `llm-judge` criterion whose file has a `Screenshots:` line is
recorded, but does not make the overall verdict `fail`; the same
criterion without that line does.
"""

import hashlib
import json
from pathlib import Path

import verifier_orchestrator


COVERS = {"AC-FOO-001": "R-FOO-001", "AC-FOO-002": "R-FOO-002"}
INTERFACE_TEXT = "# Library\n\n```\nrun()\n```"
GLOSSARY_TEXT = "# Glossary\n\nFixture glossary."
TESTING_TEXT = ""


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def bundle_get(bundle, name):
    if isinstance(bundle, dict):
        return bundle[name]
    try:
        return bundle[name]
    except Exception:
        return getattr(bundle, name)


def criterion_text_for(criterion_id):
    return "Criterion text for " + criterion_id


def requirement_text_for(covers):
    return "Requirement text for " + covers


def bundle_for(criterion_id):
    covers = COVERS.get(criterion_id, "")
    return {
        "component_id": "comp-foo",
        "criterion_id": criterion_id,
        "covers": covers,
        "criterion_text": criterion_text_for(criterion_id),
        "requirement_text": requirement_text_for(covers),
        "interface": INTERFACE_TEXT,
        "glossary": GLOSSARY_TEXT,
        "dependency_interfaces": {},
        "testing": TESTING_TEXT,
    }


def header_for(criterion_id):
    bundle = bundle_for(criterion_id)
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source():
    return (
        "COVERS = " + repr(COVERS) + "\n"
        "INTERFACE_TEXT = " + repr(INTERFACE_TEXT) + "\n"
        "GLOSSARY_TEXT = " + repr(GLOSSARY_TEXT) + "\n"
        "TESTING_TEXT = " + repr(TESTING_TEXT) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    covers = COVERS.get(criterion_id, '')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': covers,\n"
        "        'criterion_text': " + repr("Criterion text for ") + " + criterion_id,\n"
        "        'requirement_text': " + repr("Requirement text for ") + " + covers,\n"
        "        'interface': INTERFACE_TEXT,\n"
        "        'glossary': GLOSSARY_TEXT,\n"
        "        'dependency_interfaces': dict(),\n"
        "        'testing': TESTING_TEXT,\n"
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
        "        return dict(ok=self.ok, findings=list(self.findings))\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return ProbeReport()\n"
    )


def committed_test_source():
    return (
        header_for("AC-FOO-001") + "\n"
        "import foo\n"
        "\n"
        "\n"
        "def test_run_returns_one():\n"
        "    assert foo.run() == 1\n"
    )


def build_fixture(repo_root, with_screenshots):
    comp = repo_root / "specs" / "components" / "foo"

    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [fixture-team]\n"
        "depends_on: []\n"
        "realizes: [P-FOO]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component whose run() returns 1.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nrun()\n```\n\n`run()` returns the integer 1.\n",
    )
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — `run()` MUST return 1.\n",
    )
    write(
        comp / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n\n**R-FOO-002** — The rendered output MUST look bright.\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the foo module\n"
        "When run() is called\n"
        "Then it returns 1\n"
        "```\n",
    )
    ac2 = "# AC-FOO-002\n\nCovers: R-FOO-002\nKind: llm-judge\n"
    if with_screenshots:
        ac2 += "Screenshots: AC-FOO-001\n"
    ac2 += (
        "\n"
        "```gherkin\n"
        "Given the rendered foo output\n"
        "When a reviewer looks at it\n"
        "Then it looks bright\n"
        "```\n"
    )
    write(comp / "acceptance" / "AC-FOO-002.md", ac2)

    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [fixture-team]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
        "\n"
        "### CS-FOO-001\n"
        "\n"
        "Covers: P-FOO\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given foo\n"
        "When it runs\n"
        "Then it returns 1\n"
        "```\n",
    )
    write(repo_root / "specs" / "glossary.md", GLOSSARY_TEXT + "\n")

    write(repo_root / "gen" / "foo" / "foo.py", "def run():\n    return 1\n")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    write(
        repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py",
        committed_test_source(),
    )


def make_judge(log_path):
    def judge(bundle):
        criterion_id = bundle_get(bundle, "criterion_id")
        with open(log_path, "a", encoding="utf-8") as handle:
            handle.write(str(criterion_id) + "\n")
        return {"result": "fail", "rationale": "too dark"}

    return judge


def read_log(log_path):
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text(encoding="utf-8").splitlines() if line]


def criterion_entry(report, criterion_id):
    for entry in field(report, "criteria"):
        if field(entry, "id") == criterion_id:
            return entry
    raise AssertionError("no criterion entry for " + criterion_id)


def describe(report):
    return repr([dict(c) if isinstance(c, dict) else c for c in field(report, "criteria")]) + (
        " overall=" + repr(field(report, "overall"))
        + " interface_drift=" + repr(field(report, "interface_drift"))
        + " mutation_score=" + repr(field(report, "mutation_score"))
        + " mutation_error=" + repr(field(report, "mutation_error"))
    )


def test_failed_screenshot_judgment_is_advisory(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, with_screenshots=True)
    log_path = tmp_path / "judge.log"

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=make_judge(log_path))

    assert read_log(log_path) == ["AC-FOO-002"], describe(report)
    ac2 = criterion_entry(report, "AC-FOO-002")
    assert field(ac2, "result") == "fail", describe(report)
    assert field(ac2, "rationale") == "too dark", describe(report)
    assert field(report, "overall") == "pass", describe(report)


def test_failed_judgment_without_screenshots_fails_overall(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, with_screenshots=False)
    log_path = tmp_path / "judge.log"

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=make_judge(log_path))

    assert field(report, "overall") == "fail", describe(report)