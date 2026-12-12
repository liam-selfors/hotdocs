# hotdocs-criterion: sha256:978d98ccc08c2b3c2ed95699902707996f5007234c37e2556e5ce42bb23a07da
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FOO_SOURCE = "def run(a, b):\n    return a\n"

LIBRARY_MD = (
    "# Library\n"
    "\n"
    "```\n"
    "run(a, b)\n"
    "```\n"
    "\n"
    "```python\n"
    "class Helper:\n"
    "    def __init__(self, name):\n"
    "        pass\n"
    "build(x)\n"
    "```\n"
)

CRITERION_TEXT = (
    "# AC-FOO-001\n"
    "\n"
    "Covers: R-FOO-001\n"
    "Kind: generated-test\n"
    "\n"
    "```gherkin\n"
    "Given the foo module\n"
    "When run is called with 1 and 2\n"
    "Then the result is 1\n"
    "```\n"
)

REQUIREMENT_TEXT = (
    "# R-FOO-001\n"
    "\n"
    "**R-FOO-001** \u2014 `run(a, b)` MUST return `a`.\n"
)

AUTHORED_TEST = (
    "import foo\n"
    "\n"
    "\n"
    "def test_run_returns_first_argument():\n"
    "    assert foo.run(1, 2) == 1\n"
    "    assert foo.run(3, 4) == 3\n"
    "    assert foo.run(0, 5) == 0\n"
    "    assert foo.run(-7, 9) == -7\n"
)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source():
    bundle = {
        "component_id": "comp-foo",
        "criterion_id": "AC-FOO-001",
        "covers": "R-FOO-001",
        "criterion_text": CRITERION_TEXT,
        "requirement_text": REQUIREMENT_TEXT,
        "interface": LIBRARY_MD,
        "glossary": "# Glossary\n",
        "dependency_interfaces": {},
        "testing": "",
    }
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    bundle = dict(" + repr(bundle) + ")\n"
        "    bundle['component_id'] = component_id\n"
        "    bundle['criterion_id'] = criterion_id\n"
        "    return bundle\n"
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
    write(comp / "requirements" / "R-FOO-001.md", REQUIREMENT_TEXT)
    write(comp / "acceptance" / "AC-FOO-001.md", CRITERION_TEXT)
    write(comp / "interface" / "library.md", LIBRARY_MD)
    write(comp / "constraints.md", "No constraints.\n")
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(repo_root / "gen" / "foo" / "foo.py", FOO_SOURCE)
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())


def make_test_author(log_path):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/foo/generated-test/test_ac_foo_001.py",
                "content": AUTHORED_TEST,
            },
        }

    return test_author


def test_ac_verify_034_interface_drift(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    log_path = tmp_path / "author.log"
    test_author = make_test_author(log_path)

    # The bare block documents run(a, b), matching gen/foo/foo.py; the
    # ```python block (Helper, build) is an example, never documentation.
    report = verifier_orchestrator.verify("comp-foo", repo_root, test_author=test_author)
    assert field(report, "interface_drift") is False, json.dumps(
        report.to_dict() if hasattr(report, "to_dict") else report, default=str
    )

    library = repo_root / "specs" / "components" / "foo" / "interface" / "library.md"
    text = library.read_text(encoding="utf-8")
    assert text.count("\nrun(a, b)\n") == 1
    library.write_text(text.replace("\nrun(a, b)\n", "\nrun(a, b, c)\n"), encoding="utf-8")

    report2 = verifier_orchestrator.verify("comp-foo", repo_root, test_author=test_author)
    assert field(report2, "interface_drift") is True, json.dumps(
        report2.to_dict() if hasattr(report2, "to_dict") else report2, default=str
    )
    assert field(report2, "overall") == "fail"