# hotdocs-criterion: sha256:0f18f29e3ccbbaeb7d0195f09feeeaf9705423521702dc83b717e0a8f7a01f26
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


HASHED_KEYS = ("criterion_text", "requirement_text", "interface", "glossary", "testing")


def bundle_for(criterion_id):
    num = criterion_id.rsplit("-", 1)[1]
    return {
        "component_id": "comp-foo",
        "criterion_id": criterion_id,
        "covers": "R-FOO-" + num,
        "criterion_text": "Criterion text for " + criterion_id + ".",
        "requirement_text": "Requirement text for R-FOO-" + num + ".",
        "interface": "run() -> int",
        "glossary": "Glossary text.",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }


def header_hash(bundle):
    payload = json.dumps(
        {k: bundle[k] for k in HASHED_KEYS},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_fixture(repo_root):
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\nNothing here.\n",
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
        "# Foo capability\n"
        "\n"
        "Foo can run.\n",
    )
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-foo]\n"
        "realizes: [P-FOO]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Foo runs.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** - run() MUST be clearly documented.\n",
    )
    write(
        comp / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n\n**R-FOO-002** - run() MUST return 1.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nrun() -> int\n```\n\n`run()` returns 1.\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given the foo interface\n"
        "When a reviewer reads it\n"
        "Then run is clearly documented\n"
        "```\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-002.md",
        "# AC-FOO-002\n"
        "\n"
        "Covers: R-FOO-002\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the foo module\n"
        "When run is called\n"
        "Then it returns 1\n"
        "```\n",
    )

    # Code under test, exactly as the criterion states.
    write(repo_root / "gen" / "foo" / "foo.py", "def run():\n    return 1\n")

    # spec-bundle-assembler stand-in.
    bundles = {cid: bundle_for(cid) for cid in ("AC-FOO-001", "AC-FOO-002")}
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLES = " + repr(bundles) + "\n"
        "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLES[criterion_id])\n",
    )

    # test-probe stand-in: always ok, no findings.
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

    # Committed generated test for AC-FOO-002, with a correct header.
    ran = str((repo_root / "ran.txt").resolve())
    write(
        repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_002.py",
        "# hotdocs-criterion: sha256:" + header_hash(bundles["AC-FOO-002"]) + "\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def test_writes_ran_file():\n"
        "    try:\n"
        "        Path(" + repr(ran) + ").write_text('ran\\n')\n"
        "    except OSError:\n"
        "        pass\n",
    )


def test_ac_verify_036_judge_runs_after_other_criteria(tmp_path):
    repo_root = tmp_path.resolve()
    build_fixture(repo_root)
    ran = repo_root / "ran.txt"
    assert not ran.exists()

    calls = []

    def judge(bundle):
        calls.append(ran.exists())
        return {"result": "pass", "rationale": "ok"}

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=judge)

    assert len(calls) == 1, calls
    assert calls[0] is True, "ran.txt did not exist when the judge was called"

    ids = [field(c, "id") for c in field(report, "criteria")]
    assert ids == ["AC-FOO-001", "AC-FOO-002"]