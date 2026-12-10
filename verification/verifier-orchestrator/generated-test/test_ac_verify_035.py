# hotdocs-criterion: sha256:4eb3f934b2c9f093be083d2dd930e67656c2a8567f71ff911062576616f1b1b6
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BUNDLE_TEXTS = {
    "criterion_text": "Given foo is built When run is called Then it returns 1",
    "requirement_text": "R-FOO-001 run() returns 1.",
    "interface": "run() -> int",
    "glossary": "Glossary.",
    "testing": "",
}

COVERS = {"AC-FOO-001": "R-FOO-001", "AC-FOO-002": "R-FOO-002"}


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def header_line():
    payload = json.dumps(
        {k: BUNDLE_TEXTS[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def assembler_source():
    return (
        "TEXTS = " + repr(BUNDLE_TEXTS) + "\n"
        "COVERS = " + repr(COVERS) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    d = {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': COVERS.get(criterion_id, ''),\n"
        "        'dependency_interfaces': {},\n"
        "    }\n"
        "    d.update(TEXTS)\n"
        "    return d\n"
    )


def probe_source():
    return (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n"
    )


def committed_test_source():
    return (
        header_line() + "\n"
        "import foo\n"
        "\n"
        "\n"
        "def test_run_returns_one():\n"
        "    assert foo.run() == 1\n"
    )


def build_fixture(root, screenshots):
    comp = root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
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
        root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
        "\n"
        "Foo returns one.\n",
    )
    write(root / "specs" / "glossary.md", "# Glossary\n\nGlossary.\n")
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
        "# Library\n\n```\nrun() -> int\n```\n\n`run` returns 1.\n",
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
    if screenshots:
        ac2 += "Screenshots: AC-FOO-001\n"
    ac2 += (
        "\n"
        "```gherkin\n"
        "Given the rendered page\n"
        "When a reviewer looks at it\n"
        "Then it looks bright\n"
        "```\n"
    )
    write(comp / "acceptance" / "AC-FOO-002.md", ac2)

    write(root / "gen" / "foo" / "foo.py", "def run():\n    return 1\n")
    write(root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler_source())
    write(root / "gen" / "test-probe" / "test_probe.py", probe_source())
    write(
        root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py",
        committed_test_source(),
    )


def make_judge(calls):
    def judge(bundle):
        calls.append(field(bundle, "criterion_id"))
        return {"result": "fail", "rationale": "too dark"}

    return judge


def criterion(report, cid):
    entries = [c for c in field(report, "criteria") if c["id"] == cid]
    assert len(entries) == 1, entries
    return entries[0]


def test_failed_screenshot_judgment_is_advisory(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, screenshots=True)

    calls = []
    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=make_judge(calls))

    assert calls == ["AC-FOO-002"]
    ac1 = criterion(report, "AC-FOO-001")
    assert ac1["result"] == "pass", ac1
    ac2 = criterion(report, "AC-FOO-002")
    assert ac2["result"] == "fail"
    assert ac2["rationale"] == "too dark"
    assert field(report, "overall") == "pass", (
        report.to_dict() if hasattr(report, "to_dict") else report
    )


def test_failed_non_screenshot_judgment_fails_verdict(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, screenshots=False)

    calls = []
    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=make_judge(calls))

    assert field(report, "overall") == "fail"