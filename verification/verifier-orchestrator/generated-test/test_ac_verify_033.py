# hotdocs-criterion: sha256:3b3eb85e6a6358c970efae43f864ce29b5e2a870a6570702a25056acb160cd93
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BUNDLE_TEXT = {
    "criterion_text": "Given a thing\nWhen it runs\nThen it passes",
    "requirement_text": "R-QUX-001 text",
    "interface": "bar(x)",
    "glossary": "glossary text",
    "testing": "",
}


def bundle_hash():
    payload = json.dumps(
        {k: BUNDLE_TEXT[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def plant_assembler(repo_root):
    src = (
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
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", src)


def plant_probe(repo_root):
    src = (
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
    write(repo_root / "gen" / "test-probe" / "test_probe.py", src)


def plant_compiler(repo_root):
    live = (
        Path(verifier_orchestrator.__file__).resolve().parents[1] / "spec-bundle-assembler"
    ).resolve().parents[1]
    dest = repo_root / "pipeline" / "criterion-compiler"
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        live / "pipeline" / "criterion-compiler",
        dest,
        ignore=shutil.ignore_patterns("__pycache__"),
    )


def python_adapter_common():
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
    )


def plant_failing_python(repo_root):
    result = {
        "ok": False,
        "reason": "python environment: broken",
        "versions": {},
        "lockfile_sha256": None,
        "interpreter": None,
    }
    src = python_adapter_common() + (
        "def provision(repo_root):\n"
        "    return " + repr(result) + "\n"
    )
    write(repo_root / "gen" / "kind-python" / "kind_python.py", src)


def plant_wrapped_python(repo_root):
    wrapper = repo_root / "wrapper.sh"
    log = repo_root / "wrapper.log"
    wrapper.write_text(
        "#!/bin/sh\n"
        + "echo called >> " + str(log) + "\n"
        + "exec " + sys.executable + ' "$@"\n',
        encoding="utf-8",
    )
    os.chmod(wrapper, 0o755)
    result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "0.0"},
        "lockfile_sha256": None,
        "interpreter": str(wrapper),
    }
    src = python_adapter_common() + (
        "def provision(repo_root):\n"
        "    return " + repr(result) + "\n"
    )
    write(repo_root / "gen" / "kind-python" / "kind_python.py", src)


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
    )
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "A fixture capability.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Thing** - a thing.\n")
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** - Qux MUST exist.\n",
    )
    write(
        comp / "requirements" / "R-QUX-002.md",
        "# R-QUX-002\n\n**R-QUX-002** - `bar(x)` MUST return an object whose `value` is `x`.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nbar(x)\n```\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a thing\n"
        "When it runs\n"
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
        "When bar is invoked with [n]\n"
        "Then value equals 3\n"
        "```\n",
    )
    write(
        repo_root / "gen" / "qux" / "qux.py",
        "class Result:\n"
        "    def __init__(self, value):\n"
        "        self.value = value\n"
        "\n"
        "    def __getitem__(self, key):\n"
        "        return getattr(self, key)\n"
        "\n"
        "\n"
        "def bar(x):\n"
        "    return Result(x)\n",
    )
    cached = (
        "# hotdocs-criterion: sha256:" + bundle_hash() + "\n"
        "\n"
        "def test_passes():\n"
        "    assert True\n"
    )
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        cached,
    )
    plant_assembler(repo_root)
    plant_probe(repo_root)
    plant_compiler(repo_root)


def make_test_author(log_path):
    def author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("author\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": "def test_passes():\n    assert True\n",
            },
        }

    return author


def criteria_by_id(report):
    return {c["id"]: c for c in field(report, "criteria")}


def test_failing_python_adapter_fails_every_criterion_as_environment(tmp_path):
    repo_root = tmp_path.resolve() / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    plant_failing_python(repo_root)

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(tmp_path / "author.log")
    )

    crits = criteria_by_id(report)
    assert set(crits) == {"AC-QUX-001", "AC-QUX-002"}
    for cid in ("AC-QUX-001", "AC-QUX-002"):
        c = crits[cid]
        assert c["result"] == "fail", c
        assert c["failure_origin"] == "environment", c
        assert field(c["failure_detail"], "message") == "python environment: broken", c


def test_wrapped_python_adapter_runs_every_criterion_under_wrapper(tmp_path):
    repo_root = tmp_path.resolve() / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    plant_wrapped_python(repo_root)

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(tmp_path / "author.log")
    )

    crits = criteria_by_id(report)
    assert set(crits) == {"AC-QUX-001", "AC-QUX-002"}
    for cid in ("AC-QUX-001", "AC-QUX-002"):
        assert crits[cid]["result"] == "pass", crits[cid]

    log = repo_root / "wrapper.log"
    assert log.is_file()
    lines = [line for line in log.read_text(encoding="utf-8").splitlines() if line == "called"]
    assert len(lines) >= 2