# hotdocs-criterion: sha256:11573760a69245a98005291ce8ed107434a9359f6d0d0ee70d3f7341e836edeb
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


BUNDLE_FIELDS = {
    "criterion_text": "Given the foo module\nWhen run is invoked\nThen it returns 1",
    "requirement_text": "R-FOO-001: run() MUST return 1.",
    "interface": "# Library\n\nrun()",
    "glossary": "# Glossary",
    "testing": "",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def header_line():
    payload = json.dumps(
        {k: BUNDLE_FIELDS[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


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
        "owners: [team-foo]\n"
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
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team-foo]\n"
        "---\n"
        "\n"
        "# P-FOO\n"
        "\n"
        "A fixture capability.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nrun()\n```\n\n`run()` returns 1.\n",
    )
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** \u2014 `run()` MUST return 1.\n",
    )
    write(
        comp / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n\n**R-FOO-002** \u2014 The foo screen MUST be bright.\n",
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
        "When run is invoked\n"
        "Then it returns 1\n"
        "```\n",
    )
    judge_text = "# AC-FOO-002\n\nCovers: R-FOO-002\nKind: llm-judge\n"
    if screenshots:
        judge_text += "Screenshots: AC-FOO-001\n"
    judge_text += (
        "\n"
        "```gherkin\n"
        "Given the foo screen\n"
        "When it is shown\n"
        "Then it is bright\n"
        "```\n"
    )
    write(comp / "acceptance" / "AC-FOO-002.md", judge_text)

    write(repo_root / "gen" / "foo" / "foo.py", "def run():\n    return 1\n")

    write(
        repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py",
        header_line() + "\n"
        "import foo\n"
        "\n"
        "\n"
        "def test_run_returns_one():\n"
        "    assert foo.run() == 1\n",
    )

    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "FIELDS = " + repr(BUNDLE_FIELDS) + "\n"
        "\n"
        "COVERS = " + repr({"AC-FOO-001": "R-FOO-001", "AC-FOO-002": "R-FOO-002"}) + "\n"
        "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    bundle = {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': COVERS.get(criterion_id, ''),\n"
        "        'dependency_interfaces': {},\n"
        "        'fixtures': {},\n"
        "    }\n"
        "    bundle.update(FIELDS)\n"
        "    return bundle\n",
    )

    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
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
        "    return ProbeReport()\n",
    )


def make_judge(log_path):
    def judge(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(str(field(bundle, "criterion_id")) + "\n")
        return {"result": "fail", "rationale": "too dark"}

    return judge


def report_dict(report):
    try:
        return report.to_dict()
    except Exception:
        return repr(report)


def criterion(report, cid):
    for c in field(report, "criteria"):
        if field(c, "id") == cid:
            return c
    raise AssertionError("no criterion " + cid + " in " + repr(report_dict(report)))


def test_failed_screenshot_judgment_is_advisory(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, screenshots=True)
    log_path = tmp_path / "judge.log"

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=make_judge(log_path))

    calls = log_path.read_text(encoding="utf-8").splitlines() if log_path.exists() else []
    assert calls == ["AC-FOO-002"], report_dict(report)

    judged = criterion(report, "AC-FOO-002")
    assert field(judged, "result") == "fail", report_dict(report)
    assert field(judged, "rationale") == "too dark", report_dict(report)

    assert field(report, "overall") == "pass", report_dict(report)


def test_failed_plain_judgment_fails_overall(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, screenshots=False)
    log_path = tmp_path / "judge.log"

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=make_judge(log_path))

    assert field(report, "overall") == "fail", report_dict(report)