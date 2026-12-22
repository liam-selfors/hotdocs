# hotdocs-criterion: sha256:9f23f791d2af967eca20f5dfaf3d80bbce25e6fe49f35914fbcd293a4c3c2657
import json
import tempfile
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


CRITERION_TEXT = (
    "Given a number 3\n"
    "When compute is invoked with it\n"
    "Then it returns 3\n"
)

REQUIREMENT_TEXT = (
    "**R-DRIFTY-001** \u2014 compute MUST return its first argument unchanged.\n"
)

INTERFACE_TEXT = (
    "# Library\n"
    "\n"
    "```\n"
    "compute(a, b) -> int\n"
    "missing_fn(x) -> str\n"
    "```\n"
    "\n"
    "An example, never documentation:\n"
    "\n"
    "```python\n"
    "compute(1, 2, 3)\n"
    "```\n"
)

GLOSSARY_TEXT = "# Glossary\n\n- **Drift** \u2014 a mismatch.\n"


def build_fixture(repo_root, log_path):
    # Product capability so the unsealed component's realizes resolves.
    write(
        repo_root / "specs" / "product" / "drift.md",
        "---\n"
        "id: P-DRIFT\n"
        "title: Drift\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "# Drift\n"
        "\n"
        "A capability for the drift fixture.\n",
    )
    write(repo_root / "specs" / "glossary.md", GLOSSARY_TEXT)

    comp = repo_root / "specs" / "components" / "drifty"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-drifty\n"
        "title: Drifty\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-DRIFT]\n"
        "---\n"
        "# Drifty\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component whose code drifts from its interface.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(comp / "interface" / "library.md", INTERFACE_TEXT)
    write(
        comp / "requirements" / "R-DRIFTY-001.md",
        "# R-DRIFTY-001\n\n" + REQUIREMENT_TEXT,
    )
    write(
        comp / "acceptance" / "AC-DRIFTY-001.md",
        "# AC-DRIFTY-001\n"
        "\n"
        "Covers: R-DRIFTY-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n" + CRITERION_TEXT + "```\n",
    )

    # The drifted code: compute has one parameter, missing_fn is absent,
    # extra_helper is undocumented (never drift).
    write(
        repo_root / "gen" / "drifty" / "drifty.py",
        "def compute(a):\n"
        "    return a\n"
        "\n"
        "\n"
        "def extra_helper(z):\n"
        "    return z\n",
    )

    # Fake spec-bundle-assembler.
    bundle = {
        "component_id": "comp-drifty",
        "criterion_id": "AC-DRIFTY-001",
        "covers": "R-DRIFTY-001",
        "criterion_text": CRITERION_TEXT,
        "requirement_text": REQUIREMENT_TEXT,
        "interface": INTERFACE_TEXT,
        "glossary": GLOSSARY_TEXT,
        "dependency_interfaces": {},
        "testing": "",
    }
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "import json\n"
        "\n"
        "_BUNDLE = json.loads(" + repr(json.dumps(bundle)) + ")\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    result = dict(_BUNDLE)\n"
        "    result['component_id'] = component_id\n"
        "    result['criterion_id'] = criterion_id\n"
        "    return result\n",
    )

    # Fake test-probe that always passes.
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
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
        "    with open(" + repr(str(log_path)) + ", 'a') as handle:\n"
        "        handle.write('probe\\n')\n"
        "    return _Report()\n",
    )


TEST_SOURCE = (
    "import drifty\n"
    "\n"
    "\n"
    "def test_compute_returns_first_argument():\n"
    "    assert drifty.compute(3) == 3\n"
    "    assert drifty.compute(7) == 7\n"
)


def make_test_author(log_path):
    def test_author_stand_in(bundle):
        with open(log_path, "a") as handle:
            handle.write("author\n")
        return {
            "component_id": "comp-drifty",
            "criterion_id": "AC-DRIFTY-001",
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "file": {
                "path": "verification/drifty/generated-test/test_ac_drifty_001.py",
                "content": TEST_SOURCE,
            },
            "model_call_error": None,
            "repair_attempts": 0,
            "probe_findings": [],
        }

    return test_author_stand_in


def test_interface_drift_fails_overall_verdict():
    with tempfile.TemporaryDirectory() as tmp:
        repo_root = Path(tmp).resolve()
        log_path = repo_root / "calls.log"
        build_fixture(repo_root, log_path)

        report = verifier_orchestrator.verify(
            "comp-drifty",
            repo_root,
            judge=None,
            test_author=make_test_author(log_path),
        )

        assert field(report, "interface_drift") is True
        assert field(report, "overall") == "fail"

        findings = list(field(report, "interface_drift_findings"))
        assert findings == [
            "compute(a, b) is documented, but gen/drifty/drifty.py defines compute(a)",
            "missing_fn(x) is documented, but gen/drifty/drifty.py does not define it",
        ]

        # The JSON form agrees.
        as_dict = report.to_dict()
        assert as_dict["interface_drift"] is True
        assert as_dict["overall"] == "fail"
        assert as_dict["interface_drift_findings"] == findings