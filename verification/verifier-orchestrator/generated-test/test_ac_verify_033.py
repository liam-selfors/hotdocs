# hotdocs-criterion: sha256:686f1c961365cca316310dfa115c3b5cdb21da4282733e843a6e1a89aca09b06
import hashlib
import json
import os
import shlex
import shutil
import sys
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BUNDLE_TEXT = {
    "criterion_text": "Given a qux module\nWhen its cached test runs\nThen it passes",
    "requirement_text": "**R-QUX-001** - qux_value MUST return its argument as value.",
    "interface": "# Library\n\nqux_value(x)",
    "glossary": "Glossary text.",
    "testing": "",
}

GENERATED_BODY = (
    "def test_cached_passes():\n"
    "    assert 1 + 1 == 2\n"
)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def bundle_header():
    payload = json.dumps(
        {k: BUNDLE_TEXT[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def assembler_source():
    return (
        "BUNDLE_TEXT = " + repr(BUNDLE_TEXT) + "\n"
        "COVERS = " + repr({"AC-QUX-001": "R-QUX-001", "AC-QUX-002": "R-QUX-002"}) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    bundle = {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': COVERS.get(criterion_id, ''),\n"
        "        'criterion_text': BUNDLE_TEXT['criterion_text'],\n"
        "        'requirement_text': BUNDLE_TEXT['requirement_text'],\n"
        "        'interface': BUNDLE_TEXT['interface'],\n"
        "        'glossary': BUNDLE_TEXT['glossary'],\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': BUNDLE_TEXT['testing'],\n"
        "        'fixtures': {},\n"
        "    }\n"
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
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return ProbeReport()\n"
    )


def python_adapter_source(provision_result):
    return (
        "KIND = 'python'\n"
        "\n"
        "def layout_errors(*args, **kwargs):\n"
        "    return []\n"
        "\n"
        "def surface(*args, **kwargs):\n"
        "    return {'names': []}\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n"
        "\n"
        "def strength_sites(*args, **kwargs):\n"
        "    return []\n"
        "\n"
        "def apply_site(*args, **kwargs):\n"
        "    return None\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
    )


def live_root():
    return (Path(verifier_orchestrator.__file__).resolve().parents[1] / "spec-bundle-assembler").resolve().parents[1]


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Qux returns a value.\n",
    )
    write(
        repo_root / "specs" / "product" / "P-QUX.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "Qux gives back a value.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nGlossary text.\n")
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** - qux_value MUST return its argument as value.\n",
    )
    write(
        comp / "requirements" / "R-QUX-002.md",
        "# R-QUX-002\n\n**R-QUX-002** - qux_value MUST return an object whose value is x.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nqux_value(x)\n```\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a qux module\n"
        "When its cached test runs\n"
        "Then it passes\n"
        "```\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-002.md",
        "# AC-QUX-002\n"
        "\n"
        "Covers: R-QUX-002\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a n is 3\n"
        "When qux_value is invoked with {\"x\": 3}\n"
        "Then value equals 3\n"
        "```\n",
    )
    write(
        repo_root / "gen" / "qux" / "qux.py",
        "from types import SimpleNamespace\n"
        "\n"
        "\n"
        "def qux_value(x):\n"
        "    return SimpleNamespace(value=x)\n",
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        bundle_header() + "\n" + GENERATED_BODY,
    )
    src = live_root() / "pipeline" / "criterion-compiler"
    dst = repo_root / "pipeline" / "criterion-compiler"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))


def make_test_author(log_path):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("test_author\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": GENERATED_BODY,
            },
        }

    return test_author


def criteria_by_id(report):
    return {field(c, "id"): c for c in field(report, "criteria")}


def test_failing_python_adapter_fails_every_run_criterion(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        python_adapter_source(
            {
                "ok": False,
                "reason": "python environment: broken",
                "versions": {},
                "lockfile_sha256": None,
                "interpreter": None,
            }
        ),
    )

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(tmp_path / "author.log")
    )

    criteria = criteria_by_id(report)
    assert set(criteria) == {"AC-QUX-001", "AC-QUX-002"}
    for cid in ("AC-QUX-001", "AC-QUX-002"):
        c = criteria[cid]
        assert field(c, "result") == "fail", (cid, c)
        assert field(c, "failure_origin") == "environment", (cid, c)
        detail = field(c, "failure_detail")
        assert field(detail, "message") == "python environment: broken", (cid, c)


def test_wrapped_python_adapter_runs_every_criterion_under_its_interpreter(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    wrapper = repo_root / "wrapper.sh"
    log = repo_root / "wrapper.log"
    wrapper.write_text(
        "#!/bin/sh\n"
        + "echo called >> " + shlex.quote(str(log)) + "\n"
        + "exec " + shlex.quote(sys.executable) + ' "$@"\n',
        encoding="utf-8",
    )
    os.chmod(wrapper, 0o755)
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        python_adapter_source(
            {
                "ok": True,
                "reason": "",
                "versions": {"python": "0.0"},
                "lockfile_sha256": None,
                "interpreter": str(wrapper),
            }
        ),
    )

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(tmp_path / "author.log")
    )

    criteria = criteria_by_id(report)
    assert set(criteria) == {"AC-QUX-001", "AC-QUX-002"}
    for cid in ("AC-QUX-001", "AC-QUX-002"):
        assert field(criteria[cid], "result") == "pass", (cid, criteria[cid])

    assert log.is_file()
    lines = [line for line in log.read_text(encoding="utf-8").splitlines() if line == "called"]
    assert len(lines) >= 2