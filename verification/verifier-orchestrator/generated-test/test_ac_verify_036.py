# hotdocs-criterion: sha256:4d1be99465508e4a28f6ec5bd8c85686e6a4cb04001291d715073a3d5b31b8c1
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


BUNDLE_TEXT = {
    "criterion_text": "Given foo When run is called Then it returns 1",
    "requirement_text": "R-FOO-002: run() MUST return 1.",
    "interface": "run()",
    "glossary": "Glossary text.",
    "testing": "",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def bundle_hash():
    payload = json.dumps(
        {k: BUNDLE_TEXT[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_fixture(repo_root):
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
        "Foo capability.\n",
    )
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — Foo MUST be clear.\n",
    )
    write(
        comp / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n\n**R-FOO-002** — run() MUST return 1.\n",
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
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given the foo spec\n"
        "When a reader reads it\n"
        "Then it is clear\n"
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
        "Given foo\n"
        "When run is called\n"
        "Then it returns 1\n"
        "```\n",
    )
    write(repo_root / "gen" / "foo" / "foo.py", "def run():\n    return 1\n")

    assembler_src = (
        "BUNDLE_TEXT = " + repr(BUNDLE_TEXT) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    covers = 'R-FOO-001' if criterion_id == 'AC-FOO-001' else 'R-FOO-002'\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': covers,\n"
        "        'criterion_text': BUNDLE_TEXT['criterion_text'],\n"
        "        'requirement_text': BUNDLE_TEXT['requirement_text'],\n"
        "        'interface': BUNDLE_TEXT['interface'],\n"
        "        'glossary': BUNDLE_TEXT['glossary'],\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': BUNDLE_TEXT['testing'],\n"
        "        'fixtures': {},\n"
        "    }\n"
    )
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler_src)

    probe_src = (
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
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_src)

    ran = str((repo_root / "ran.txt").resolve())
    test_src = (
        "# hotdocs-criterion: sha256:" + bundle_hash() + "\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def test_writes_ran():\n"
        "    Path(" + repr(ran) + ").write_text('ran\\n')\n"
        "    assert True\n"
    )
    write(
        repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_002.py",
        test_src,
    )


def test_llm_judge_runs_after_generated_test_and_order_kept(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    ran = repo_root / "ran.txt"
    log = tmp_path / "judge.log"
    assert not ran.exists()

    def judge(bundle):
        with open(log, "a", encoding="utf-8") as fh:
            fh.write(("exists" if ran.exists() else "missing") + "\n")
        return {"result": "pass", "rationale": "ok"}

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=judge)

    calls = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    assert len(calls) == 1, calls
    assert calls[0] == "exists", calls

    criteria = field(report, "criteria")
    ids = [field(c, "id") for c in criteria]
    assert ids == ["AC-FOO-001", "AC-FOO-002"], ids