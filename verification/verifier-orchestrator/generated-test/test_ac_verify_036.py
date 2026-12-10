# hotdocs-criterion: sha256:79fe7aeaffb3c05328de9a0a386e39fc3f3b63fb9326cd5f8bfaa727a8a0cedf
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def header_for(bundle):
    keys = ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    payload = json.dumps(
        {k: bundle[k] for k in keys},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_fixture(repo_root):
    ran_path = str((repo_root / "ran.txt").resolve())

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
        "owners: [team-foo]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
        "\n"
        "The fixture capability foo realizes.\n",
    )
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
        "Foo returns one.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nrun() -> int\n```\n\n`run()` returns 1.\n",
    )
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** - The interface MUST be clearly documented.\n",
    )
    write(
        comp / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n\n**R-FOO-002** - `run()` MUST return 1.\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given the interface of foo\n"
        "When a reviewer reads it\n"
        "Then run() is clearly documented\n"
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
        "When run() is called\n"
        "Then it returns 1\n"
        "```\n",
    )

    write(repo_root / "gen" / "foo" / "foo.py", "def run():\n    return 1\n")

    bundles = {}
    for cid, covers, ctext, rtext in (
        ("AC-FOO-001", "R-FOO-001", "Then run() is clearly documented",
         "The interface MUST be clearly documented."),
        ("AC-FOO-002", "R-FOO-002", "Then it returns 1", "run() MUST return 1."),
    ):
        bundles[cid] = {
            "component_id": "comp-foo",
            "criterion_id": cid,
            "covers": covers,
            "criterion_text": ctext,
            "requirement_text": rtext,
            "interface": "run() -> int",
            "glossary": "Foo - a fixture term.",
            "dependency_interfaces": {},
            "testing": "",
        }

    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLES = " + repr(bundles) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLES[criterion_id])\n",
    )
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "class _ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _ProbeReport()\n",
    )

    committed = (
        header_for(bundles["AC-FOO-002"]) + "\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def test_writes_ran_file():\n"
        "    Path(" + repr(ran_path) + ").write_text('ran\\n')\n"
        "    assert True\n"
    )
    write(
        repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_002.py",
        committed,
    )
    return Path(ran_path)


def test_ac_verify_036_judge_runs_after_other_criteria(tmp_path):
    repo_root = (tmp_path / "repo").resolve()
    repo_root.mkdir()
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