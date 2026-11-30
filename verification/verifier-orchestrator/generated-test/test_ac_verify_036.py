# hotdocs-criterion: sha256:fafea511922045589c8d67c1ac80a9afea5e300840cd626fc5d6d2248e3f9449
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BUNDLE_TEXTS = {
    "criterion_text": "Given a foo When run is called Then it returns 1",
    "requirement_text": "R-FOO text: run returns 1.",
    "interface": "# Library\n\n```\nrun()\n```",
    "glossary": "# Glossary",
    "testing": "",
}


def header_for(texts):
    payload = json.dumps(
        {k: texts[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source():
    src = ""
    src += "TEXTS = " + repr(BUNDLE_TEXTS) + "\n\n"
    src += "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    src += "    covers = 'R-FOO-' + criterion_id.split('-')[-1]\n"
    src += "    bundle = {\n"
    src += "        'component_id': component_id,\n"
    src += "        'criterion_id': criterion_id,\n"
    src += "        'covers': covers,\n"
    src += "        'criterion_text': TEXTS['criterion_text'],\n"
    src += "        'requirement_text': TEXTS['requirement_text'],\n"
    src += "        'interface': TEXTS['interface'],\n"
    src += "        'glossary': TEXTS['glossary'],\n"
    src += "        'dependency_interfaces': {},\n"
    src += "        'testing': TEXTS['testing'],\n"
    src += "    }\n"
    src += "    return bundle\n"
    return src


def probe_source():
    src = ""
    src += "class ProbeReport:\n"
    src += "    def __init__(self):\n"
    src += "        self.ok = True\n"
    src += "        self.findings = []\n"
    src += "    def to_dict(self):\n"
    src += "        return {'ok': self.ok, 'findings': list(self.findings)}\n\n"
    src += "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
    src += "    return ProbeReport()\n"
    return src


def committed_test_source(ran_path):
    src = header_for(BUNDLE_TEXTS) + "\n"
    src += "from pathlib import Path\n\n\n"
    src += "def test_writes_ran_marker():\n"
    src += "    Path(" + repr(str(ran_path)) + ").write_text('ran\\n')\n"
    src += "    assert True\n"
    return src


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "depends_on: []\n"
        "realizes: [P-FOO]\n"
        "---\n"
        "# Foo\n\n"
        "## Purpose\n\n"
        "A fixture component.\n",
    )
    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "---\n"
        "# Foo capability\n\n"
        "A fixture capability.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nrun()\n```\n\n`run()` returns 1.\n",
    )
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — The code MUST be clearly written.\n",
    )
    write(
        comp / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n\n**R-FOO-002** — `run()` MUST return 1.\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\n"
        "Covers: R-FOO-001\n"
        "Kind: llm-judge\n\n"
        "```gherkin\n"
        "Given the code of foo\n"
        "When a reviewer reads it\n"
        "Then it is clearly written\n"
        "```\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-002.md",
        "# AC-FOO-002\n\n"
        "Covers: R-FOO-002\n"
        "Kind: generated-test\n\n"
        "```gherkin\n"
        "Given the foo module\n"
        "When run is called\n"
        "Then it returns 1\n"
        "```\n",
    )
    write(repo_root / "gen" / "foo" / "foo.py", "def run():\n    return 1\n")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    ran_path = repo_root / "ran.txt"
    write(
        repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_002.py",
        committed_test_source(ran_path),
    )
    return ran_path


def test_llm_judge_runs_after_other_criteria_and_order_is_kept(tmp_path):
    repo_root = tmp_path.resolve()
    ran_path = build_fixture(repo_root)
    assert not ran_path.exists()

    calls = []

    def judge(bundle):
        calls.append(ran_path.exists())
        return {"result": "pass", "rationale": "ok"}

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=judge)

    assert len(calls) == 1, calls
    assert calls[0] is True, "ran.txt did not exist when the judge was called"

    criteria = field(report, "criteria")
    ids = [field(c, "id") for c in criteria]
    assert ids == ["AC-FOO-001", "AC-FOO-002"], ids