# hotdocs-criterion: sha256:ef9fa5d227e6080b3dfe1a18b9dc108236a7ae32462aed5606e948475e968274
import re
from pathlib import Path

import test_author


EXPECTED_LINE = (
    "- A unit file (`constraints.md`, or anything under `requirements/`, "
    "`interface/` or `acceptance/`) carries no frontmatter at all."
)


def _write_probe_stand_in(repo_root, log_path):
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "import dataclasses\n"
        "\n"
        "GATE_VERSION = 'test-probe@1.6.0'\n"
        "\n"
        "\n"
        "@dataclasses.dataclass\n"
        "class ProbeReport:\n"
        "    ok: bool\n"
        "    findings: list\n"
        "    tests_run: int\n"
        "    tests_reached: int\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings),\n"
        "                'tests_run': self.tests_run, 'tests_reached': self.tests_reached}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write('probe\\n')\n"
        "    return ProbeReport(ok=True, findings=[], tests_run=1, tests_reached=1)\n"
    )
    (probe_dir / "test_probe.py").write_text(source, encoding="utf-8")


def _make_mock(prompt_dir):
    prompt_dir.mkdir(parents=True, exist_ok=True)
    counter = {"n": 0}

    def backend(prompt, model, **params):
        idx = counter["n"]
        counter["n"] += 1
        (prompt_dir / ("prompt_" + str(idx).zfill(4) + ".txt")).write_text(
            prompt, encoding="utf-8"
        )
        nonce = re.findall(r"-----BEGIN FILE ([0-9a-f]{32})-----", prompt)[-1]
        body = "def test_placeholder():\n    assert True\n"
        text = (
            "-----BEGIN FILE " + nonce + "-----\n"
            + body
            + "\n-----END FILE " + nonce + "-----"
        )
        return {
            "text": text,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    return backend


def test_ac_author_018_prompt_holds_unit_file_rule(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)

    probe_log = tmp_path / "probe_calls.log"
    _write_probe_stand_in(repo_root, probe_log)

    prompt_dir = tmp_path / "prompts"
    backend = _make_mock(prompt_dir)

    bundle = {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget When made Then it exists",
        "requirement_text": "R-WIDGET-MAKER-001 The maker MUST make widgets.",
        "interface": "make_widget(name: str) -> dict",
        "glossary": "",
        "dependency_interfaces": {},
    }

    test_author.author_test(bundle, "mock", repo_root=repo_root, llm_backend=backend)

    recorded = sorted(prompt_dir.glob("prompt_*.txt"))
    assert recorded, "the mock model was never called"
    first_prompt = recorded[0].read_text(encoding="utf-8")
    assert EXPECTED_LINE in first_prompt.splitlines()