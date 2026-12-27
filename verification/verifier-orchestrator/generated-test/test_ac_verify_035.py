# hotdocs-criterion: sha256:27d95d2572b900616ae7940662db14371822c069ca6090fac616bbb7301a15e6
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


CRITERION_TEXT = "Given foo When run is called Then it returns 1"
REQUIREMENT_TEXT = "R-FOO text"
INTERFACE_TEXT = "run()"
GLOSSARY_TEXT = "Glossary text"
TESTING_TEXT = ""


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def bundle_header():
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
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-' + criterion_id.split('-')[-1],\n"
        "        'criterion_text': " + repr(CRITERION_TEXT) + ",\n"
        "        'requirement_text': " + repr(REQUIREMENT_TEXT) + ",\n"
        "        'interface': " + repr(INTERFACE_TEXT) + ",\n"
        "        'glossary': " + repr(GLOSSARY_TEXT) + ",\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': " + repr(TESTING_TEXT) + ",\n"
        "        'fixtures': {},\n"
        "    }\n"
    )


def probe_source():
    return (
        "class ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return ProbeReport()\n"
    )


def committed_test_source():
    return (
        bundle_header() + "\n"
        "import foo\n"
        "\n"
        "\n"
        "def test_run_returns_one():\n"
        "    assert foo.run() == 1\n"
    )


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
        "A fixture component.\n",
    )
    write(
        repo_root / "specs" / "product" / "P-FOO.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [tester]\n"
        "---\n"
        "\n"
        "# P-FOO\n"
        "\n"
        "A fixture capability.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNothing here.\n")
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — `run()` MUST return 1.\n",
    )
    write(
        comp / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n\n**R-FOO-002** — The rendered page MUST look bright.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nrun()\n```\n\n`run()` returns 1.\n",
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
    judge_lines = "# AC-FOO-002\n\nCovers: R-FOO-002\nKind: llm-judge\n"
    if screenshots:
        judge_lines += "Screenshots: AC-FOO-001\n"
    judge_lines += (
        "\n"
        "```gherkin\n"
        "Given the rendered page\n"
        "When a reviewer looks at it\n"
        "Then it looks bright\n"
        "```\n"
    )
    write(comp / "acceptance" / "AC-FOO-002.md", judge_lines)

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
        crit = bundle["criterion_id"] if isinstance(bundle, dict) else getattr(bundle, "criterion_id")
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(str(crit) + "\n")
        return {"result": "fail", "rationale": "too dark"}

    return judge


def read_log(log_path):
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text(encoding="utf-8").splitlines() if line]


def criterion(report, cid):
    for c in field(report, "criteria"):
        if field(c, "id") == cid:
            return c
    raise AssertionError("criterion " + cid + " not in report")


def test_screenshot_judgment_failure_is_advisory(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, screenshots=True)
    log_path = tmp_path / "judge.log"

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=make_judge(log_path))

    assert read_log(log_path) == ["AC-FOO-002"]
    c2 = criterion(report, "AC-FOO-002")
    assert field(c2, "result") == "fail"
    assert field(c2, "rationale") == "too dark"
    c1 = criterion(report, "AC-FOO-001")
    assert field(c1, "result") == "pass"
    assert field(report, "overall") == "pass"


def test_non_screenshot_judgment_failure_fails_verdict(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, screenshots=False)
    log_path = tmp_path / "judge.log"

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=make_judge(log_path))

    assert read_log(log_path) == ["AC-FOO-002"]
    c2 = criterion(report, "AC-FOO-002")
    assert field(c2, "result") == "fail"
    assert field(report, "overall") == "fail"