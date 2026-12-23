# hotdocs-criterion: sha256:5325726f11ce5fe067d95857c0a2c543e2070f80061c0fc144c602f56b21e480
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


BUNDLE_TEXTS = {
    "criterion_text": "Given the fixture\nWhen run is invoked\nThen it returns 1",
    "requirement_text": "**R-FOO-001** - run() MUST return 1.",
    "interface": "# Library\n\n```\nrun()\n```",
    "glossary": "# Glossary\n\nNothing here.",
    "testing": "",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def bundle_value(bundle, name):
    if isinstance(bundle, dict):
        return bundle[name]
    try:
        return bundle[name]
    except Exception:
        return getattr(bundle, name)


def header_line():
    payload = json.dumps(
        {k: BUNDLE_TEXTS[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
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
        "TEXTS = " + repr(BUNDLE_TEXTS) + "\n"
        "\n"
        "COVERS = {'AC-FOO-001': 'R-FOO-001', 'AC-FOO-002': 'R-FOO-002'}\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': COVERS.get(criterion_id, ''),\n"
        "        'criterion_text': TEXTS['criterion_text'],\n"
        "        'requirement_text': TEXTS['requirement_text'],\n"
        "        'interface': TEXTS['interface'],\n"
        "        'glossary': TEXTS['glossary'],\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': TEXTS['testing'],\n"
        "        'fixtures': {},\n"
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
    comp = repo_root / "specs" / "components" / "foo"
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
        "owners: [team]\n"
        "---\n"
        "# Foo capability\n"
        "\n"
        "Users get one.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNothing here.\n")
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** - run() MUST return 1.\n",
    )
    write(
        comp / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n\n**R-FOO-002** - The rendered page MUST be bright.\n",
    )
    write(comp / "interface" / "library.md", "# Library\n\n```\nrun()\n```\n")
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the fixture\n"
        "When run is invoked\n"
        "Then it returns 1\n"
        "```\n",
    )
    lines = "# AC-FOO-002\n\nCovers: R-FOO-002\nKind: llm-judge\n"
    if screenshots:
        lines += "Screenshots: AC-FOO-001\n"
    lines += (
        "\n"
        "```gherkin\n"
        "Given the rendered page\n"
        "When a reviewer looks at it\n"
        "Then it is bright\n"
        "```\n"
    )
    write(comp / "acceptance" / "AC-FOO-002.md", lines)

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
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())


def make_judge(log_path):
    def judge(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(str(bundle_value(bundle, "criterion_id")) + "\n")
        return {"result": "fail", "rationale": "too dark"}

    return judge


def criterion(report, cid):
    for c in field(report, "criteria"):
        if c["id"] == cid:
            return c
    raise AssertionError("no criterion " + cid + " in report")


def read_log(log_path):
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text(encoding="utf-8").splitlines() if line]


def test_failed_screenshot_judgment_is_advisory(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, screenshots=True)
    log_path = tmp_path / "judge.log"

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=make_judge(log_path))

    assert read_log(log_path) == ["AC-FOO-002"]
    ac2 = criterion(report, "AC-FOO-002")
    assert ac2["result"] == "fail"
    assert ac2.get("rationale") == "too dark"
    assert criterion(report, "AC-FOO-001")["result"] == "pass"
    assert field(report, "overall") == "pass"


def test_failed_non_screenshot_judgment_fails_overall(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, screenshots=False)
    log_path = tmp_path / "judge.log"

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=make_judge(log_path))

    assert criterion(report, "AC-FOO-002")["result"] == "fail"
    assert field(report, "overall") == "fail"