# hotdocs-criterion: sha256:5e061896017d4693471b3488d3068b88a01103855b8002f0d9749e157985a84a
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BUNDLE_TEXTS = {
    "criterion_text": "Given a qux fixture\nWhen the test runs\nThen it passes",
    "requirement_text": "**R-QUX-001** - The qux test MUST pass.",
    "interface": "# Library\n\nbar(x)",
    "glossary": "# Glossary",
    "testing": "",
}


def header_line():
    payload = json.dumps(
        {k: BUNDLE_TEXTS[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def live_root():
    return (
        Path(verifier_orchestrator.__file__).resolve().parents[1] / "spec-bundle-assembler"
    ).resolve().parents[1]


def assembler_source():
    return (
        "BUNDLE_TEXTS = " + repr(BUNDLE_TEXTS) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    n = criterion_id.split('-')[-1]\n"
        "    d = {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-QUX-' + n}\n"
        "    d.update(BUNDLE_TEXTS)\n"
        "    d['dependency_interfaces'] = {}\n"
        "    d['fixtures'] = {}\n"
        "    return d\n"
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


def python_adapter_source(mode, repo_root):
    if mode == "failing":
        report = {
            "ok": False,
            "reason": "python environment: broken",
            "versions": {},
            "lockfile_sha256": None,
            "interpreter": None,
        }
    else:
        report = {
            "ok": True,
            "reason": "",
            "versions": {"python": "0.0"},
            "lockfile_sha256": None,
            "interpreter": str(repo_root / "wrapper.sh"),
        }
    return (
        "KIND = 'python'\n"
        "\n"
        "\n"
        "def layout_errors(*args, **kwargs):\n"
        "    return []\n"
        "\n"
        "\n"
        "def surface(*args, **kwargs):\n"
        "    return {'names': []}\n"
        "\n"
        "\n"
        "def guidance(*args, **kwargs):\n"
        "    return {'generator': '', 'test_author': ''}\n"
        "\n"
        "\n"
        "def strength_sites(*args, **kwargs):\n"
        "    return []\n"
        "\n"
        "\n"
        "def apply_site(*args, **kwargs):\n"
        "    return None\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return dict(" + repr(report) + ")\n"
    )


def build_fixture(repo_root, mode):
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team-qux]\n"
        "realizes: [P-QUX]\n"
        "depends_on: []\n"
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
        "owners: [team-qux]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "A fixture capability.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nbar(x)\n```\n\n`bar` returns an object whose `value` is `x`.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** - The qux test MUST pass.\n",
    )
    write(
        comp / "requirements" / "R-QUX-002.md",
        "# R-QUX-002\n\n**R-QUX-002** - `bar(x)` MUST return an object whose `value` is `x`.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a qux fixture\n"
        "When the test runs\n"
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
        "Given a x is 5\n"
        "When bar is invoked with 5\n"
        "Then value equals 5\n"
        "```\n",
    )
    write(
        repo_root / "gen" / "qux" / "qux.py",
        "class Box(dict):\n"
        "    def __getattr__(self, name):\n"
        "        return self[name]\n"
        "\n"
        "\n"
        "def bar(x):\n"
        "    return Box(value=x)\n",
    )
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        header_line() + "\n"
        "\n"
        "\n"
        "def test_passes():\n"
        "    assert 1 + 1 == 2\n",
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        python_adapter_source(mode, repo_root),
    )
    src = live_root() / "pipeline" / "criterion-compiler"
    dst = repo_root / "pipeline" / "criterion-compiler"
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
    if mode == "wrapped":
        wrapper = repo_root / "wrapper.sh"
        wrapper.write_text(
            "#!/bin/sh\n"
            "echo called >> " + str(repo_root / "wrapper.log") + "\n"
            "exec " + sys.executable + ' "$@"\n',
            encoding="utf-8",
        )
        os.chmod(wrapper, 0o755)


def make_test_author(log_path):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("author\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "test_ac_qux_001.py",
                "content": "def test_passes():\n    assert 1 + 1 == 2\n",
            },
        }

    return test_author


def criteria_by_id(report):
    return {field(c, "id"): c for c in field(report, "criteria")}


def test_failing_python_adapter_fails_both_criteria_as_environment(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, "failing")
    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(tmp_path / "author.log")
    )
    by_id = criteria_by_id(report)
    assert set(by_id) >= {"AC-QUX-001", "AC-QUX-002"}
    for cid in ("AC-QUX-001", "AC-QUX-002"):
        c = by_id[cid]
        assert field(c, "result") == "fail", (cid, c)
        assert field(c, "failure_origin") == "environment", (cid, c)
        assert field(field(c, "failure_detail"), "message") == "python environment: broken", (cid, c)


def test_wrapped_python_adapter_runs_every_criterion_under_its_interpreter(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, "wrapped")
    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(tmp_path / "author.log")
    )
    by_id = criteria_by_id(report)
    assert set(by_id) >= {"AC-QUX-001", "AC-QUX-002"}
    for cid in ("AC-QUX-001", "AC-QUX-002"):
        assert field(by_id[cid], "result") == "pass", (cid, by_id[cid])
    log = repo_root / "wrapper.log"
    assert log.is_file()
    lines = [line for line in log.read_text(encoding="utf-8").splitlines() if line == "called"]
    assert len(lines) >= 2, lines