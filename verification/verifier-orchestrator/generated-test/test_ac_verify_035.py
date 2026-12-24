# hotdocs-criterion: sha256:64dfe10ffdb2577e3efd709d1e8af8dc42589c1c55d7b9b9b14e9917ac703cab
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


FOO_SOURCE = "def run():\n    return 1\n"

INTERFACE_TEXT = "run()"

ASSEMBLER_SOURCE = (
    "INTERFACE = " + repr(INTERFACE_TEXT) + "\n"
    "COVERS = " + repr({"AC-FOO-001": "R-FOO-001", "AC-FOO-002": "R-FOO-002"}) + "\n"
    "\n"
    "\n"
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criterion_id': criterion_id,\n"
    "        'covers': COVERS.get(criterion_id, ''),\n"
    "        'criterion_text': 'criterion text for ' + criterion_id,\n"
    "        'requirement_text': 'requirement text for ' + criterion_id,\n"
    "        'interface': INTERFACE,\n"
    "        'glossary': 'glossary text',\n"
    "        'dependency_interfaces': dict(),\n"
    "        'testing': '',\n"
    "        'fixtures': dict(),\n"
    "    }\n"
)

PROBE_SOURCE = (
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


def bundle_hash(criterion_id):
    bundle = {
        "criterion_text": "criterion text for " + criterion_id,
        "requirement_text": "requirement text for " + criterion_id,
        "interface": INTERFACE_TEXT,
        "glossary": "glossary text",
        "testing": "",
    }
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_fixture(repo_root, with_screenshots):
    repo_root = Path(repo_root)
    comp = repo_root / "specs" / "components" / "foo"

    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Foo** - a fixture term.\n",
    )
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
        "Foo runs.\n",
    )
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
        "Foo returns one.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** - `run()` MUST return 1.\n",
    )
    write(
        comp / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n\n**R-FOO-002** - The output MUST look bright.\n",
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
        "When run is called\n"
        "Then it returns 1\n"
        "```\n",
    )
    ac2 = (
        "# AC-FOO-002\n"
        "\n"
        "Covers: R-FOO-002\n"
        "Kind: llm-judge\n"
    )
    if with_screenshots:
        ac2 += "Screenshots: AC-FOO-001\n"
    ac2 += (
        "\n"
        "```gherkin\n"
        "Given the foo output\n"
        "When a judge looks at it\n"
        "Then it looks bright\n"
        "```\n"
    )
    write(comp / "acceptance" / "AC-FOO-002.md", ac2)

    write(repo_root / "gen" / "foo" / "foo.py", FOO_SOURCE)
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        ASSEMBLER_SOURCE,
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)

    write(
        repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py",
        "# hotdocs-criterion: sha256:" + bundle_hash("AC-FOO-001") + "\n"
        "from foo import run\n"
        "\n"
        "\n"
        "def test_run_returns_one():\n"
        "    assert run() == 1\n",
    )
    return repo_root


def make_judge(log_path):
    log_path = Path(log_path)

    def judge(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(str(field(bundle, "criterion_id")) + "\n")
        return {"result": "fail", "rationale": "too dark"}

    return judge


def judge_calls(log_path):
    log_path = Path(log_path)
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text(encoding="utf-8").splitlines() if line]


def criterion(report, criterion_id):
    for c in field(report, "criteria"):
        if field(c, "id") == criterion_id:
            return c
    raise AssertionError("no criterion " + criterion_id + " in report")


def test_failed_screenshot_judgment_is_advisory(tmp_path):
    repo_root = build_fixture(tmp_path / "repo", with_screenshots=True)
    log = tmp_path / "judge.log"

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=make_judge(log))

    assert judge_calls(log) == ["AC-FOO-002"]
    ac2 = criterion(report, "AC-FOO-002")
    assert field(ac2, "result") == "fail"
    assert field(ac2, "rationale") == "too dark"
    assert field(report, "overall") == "pass"


def test_failed_plain_llm_judgment_fails_overall(tmp_path):
    repo_root = build_fixture(tmp_path / "repo", with_screenshots=False)
    log = tmp_path / "judge.log"

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=make_judge(log))

    assert judge_calls(log) == ["AC-FOO-002"]
    assert field(criterion(report, "AC-FOO-002"), "result") == "fail"
    assert field(report, "overall") == "fail"