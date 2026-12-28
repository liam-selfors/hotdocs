# hotdocs-criterion: sha256:ef4dc3d03ab344717bf8b26a8fc58f1299105d47c340cff9deb0074537a9753e
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def bundle_field(bundle, name):
    try:
        return bundle[name]
    except (TypeError, KeyError):
        return getattr(bundle, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def stand_in_bundle(criterion_id):
    return {
        "component_id": "comp-foo",
        "criterion_id": criterion_id,
        "covers": "R-FOO-" + criterion_id.split("-")[-1],
        "criterion_text": "criterion text for " + criterion_id,
        "requirement_text": "requirement text for " + criterion_id,
        "interface": "interface text",
        "glossary": "glossary text",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }


ASSEMBLER_SOURCE = (
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criterion_id': criterion_id,\n"
    "        'covers': 'R-FOO-' + criterion_id.split('-')[-1],\n"
    "        'criterion_text': 'criterion text for ' + criterion_id,\n"
    "        'requirement_text': 'requirement text for ' + criterion_id,\n"
    "        'interface': 'interface text',\n"
    "        'glossary': 'glossary text',\n"
    "        'dependency_interfaces': dict(),\n"
    "        'testing': '',\n"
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
    "        return dict(ok=True, findings=[])\n"
    "\n"
    "\n"
    "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
    "    return _Report()\n"
)

TEST_BODY = (
    "import foo\n"
    "\n"
    "\n"
    "def test_run_returns_one():\n"
    "    assert foo.run() == 1\n"
)


def header_for(bundle):
    keys = ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    payload = json.dumps(
        {k: bundle[k] for k in keys},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_fixture(repo_root, with_screenshots):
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
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNothing here.\n")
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
        "# Library\n\n```\nrun()\n```\n\nThe module is `foo`; `run()` returns 1.\n",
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
        "Given the foo screen\n"
        "When it is shown\n"
        "Then it looks bright\n"
        "```\n"
    )
    write(comp / "acceptance" / "AC-FOO-002.md", ac2)

    write(repo_root / "gen" / "foo" / "foo.py", "def run():\n    return 1\n")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        ASSEMBLER_SOURCE,
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)

    committed = header_for(stand_in_bundle("AC-FOO-001")) + "\n" + TEST_BODY
    write(
        repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py",
        committed,
    )


def make_judge(calls):
    def judge(bundle):
        calls.append(bundle_field(bundle, "criterion_id"))
        return {"result": "fail", "rationale": "too dark"}

    return judge


def author_fallback(bundle):
    return {
        "model": "stand-in",
        "seed": 0,
        "prompt_version": "v0",
        "cache_hit": False,
        "model_call_error": None,
        "file": {"path": "ignored.py", "content": TEST_BODY},
    }


def criteria_by_id(report):
    return {field(c, "id"): c for c in field(report, "criteria")}


def test_failed_screenshot_judgment_is_advisory_but_plain_judgment_fails(tmp_path):
    # Scenario 1: a Screenshots: line makes the failed judgment advisory.
    repo1 = tmp_path / "with_screenshots"
    repo1.mkdir()
    build_fixture(repo1, with_screenshots=True)
    calls1 = []
    report1 = verifier_orchestrator.verify(
        "comp-foo", repo1, judge=make_judge(calls1), test_author=author_fallback
    )
    crit1 = criteria_by_id(report1)

    assert calls1 == ["AC-FOO-002"]
    assert field(crit1["AC-FOO-002"], "result") == "fail"
    assert field(crit1["AC-FOO-002"], "rationale") == "too dark"
    assert field(crit1["AC-FOO-001"], "result") == "pass"
    assert field(report1, "overall") == "pass"

    # Scenario 2: the same fixture without the Screenshots: line.
    repo2 = tmp_path / "without_screenshots"
    repo2.mkdir()
    build_fixture(repo2, with_screenshots=False)
    calls2 = []
    report2 = verifier_orchestrator.verify(
        "comp-foo", repo2, judge=make_judge(calls2), test_author=author_fallback
    )
    crit2 = criteria_by_id(report2)

    assert calls2 == ["AC-FOO-002"]
    assert field(crit2["AC-FOO-001"], "result") == "pass"
    assert field(crit2["AC-FOO-002"], "result") == "fail"
    assert field(report2, "interface_drift") is False
    assert field(report2, "overall") == "fail"