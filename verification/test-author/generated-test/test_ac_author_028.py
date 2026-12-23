# hotdocs-criterion: sha256:394ce0223a6caa6ddbf4043965e4d281697c4020b0d7e8fdc28b00971ab0b401
import hashlib
import json
import re
from pathlib import Path

import test_author


HEADER_PREFIX = "# hotdocs-criterion:"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_bundle(testing):
    return {
        "component_id": "comp-foo",
        "criterion_id": "AC-FOO-001",
        "covers": "R-X-1",
        "criterion_text": "Given a\nWhen b\nThen c",
        "requirement_text": "R-X-1 MUST c",
        "interface": "I",
        "glossary": "G",
        "dependency_interfaces": {},
        "testing": testing,
    }


def expected_hex(bundle):
    payload = {
        k: bundle[k]
        for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    }
    text = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def plant_probe(repo_root, log_path):
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "        self.tests_run = 1\n"
        "        self.tests_reached = 1\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings),\n"
        "                'tests_run': self.tests_run, 'tests_reached': self.tests_reached}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write('probe\\n')\n"
        "    return _Report()\n"
    )
    (probe_dir / "test_probe.py").write_text(source, encoding="utf-8")


def make_backend(content):
    def backend(prompt, model, **params):
        nonce = re.findall(r"-----BEGIN FILE ([0-9a-f]{32})-----", prompt)[-1]
        text = (
            "-----BEGIN FILE " + nonce + "-----\n"
            + content
            + "\n-----END FILE " + nonce + "-----"
        )
        return {
            "text": text,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    return backend


def run_author(tmp_path, monkeypatch, name, bundle, content):
    repo_root = tmp_path / name
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)
    log_path = tmp_path / (name + "-probe.log")
    plant_probe(repo_root, log_path)
    result = test_author.author_test(
        bundle, "mock", repo_root=repo_root, llm_backend=make_backend(content)
    )
    return repo_root, result, log_path


def test_ac_author_028_criterion_header(tmp_path, monkeypatch):
    # Scenario 1: header computed from the bundle, followed by the model's content.
    bundle1 = make_bundle("T")
    hex1 = expected_hex(bundle1)
    repo1, result1, log1 = run_author(tmp_path, monkeypatch, "r1", bundle1, "import x")

    assert field(result1, "model_call_error") is None
    file1 = field(result1, "file")
    assert file1 is not None
    expected1 = "# hotdocs-criterion: sha256:" + hex1 + "\n" + "import x"
    content1 = field(file1, "content")
    assert content1 == expected1
    written1 = (repo1 / field(file1, "path")).read_text(encoding="utf-8")
    assert written1 == expected1
    assert log1.is_file()

    # Scenario 2: changing testing changes the header's hex.
    bundle2 = make_bundle("T2")
    repo2, result2, _ = run_author(tmp_path, monkeypatch, "r2", bundle2, "import x")
    assert field(result2, "model_call_error") is None
    file2 = field(result2, "file")
    assert file2 is not None
    first2 = field(file2, "content").split("\n", 1)[0]
    assert first2.startswith("# hotdocs-criterion: sha256:")
    hex2 = first2[len("# hotdocs-criterion: sha256:"):]
    assert hex2 == expected_hex(bundle2)
    assert hex2 != hex1

    # Scenario 3: a model-supplied header line is replaced, never repeated.
    bundle3 = make_bundle("T")
    repo3, result3, _ = run_author(
        tmp_path, monkeypatch, "r3", bundle3,
        "# hotdocs-criterion: sha256:0000\nimport x",
    )
    assert field(result3, "model_call_error") is None
    file3 = field(result3, "file")
    assert file3 is not None
    content3 = field(file3, "content")
    lines3 = content3.split("\n")
    header_lines = [ln for ln in lines3 if ln.startswith(HEADER_PREFIX)]
    assert len(header_lines) == 1
    assert lines3[0].startswith(HEADER_PREFIX)
    assert lines3[0] == "# hotdocs-criterion: sha256:" + expected_hex(bundle3)
    assert content3 == "# hotdocs-criterion: sha256:" + expected_hex(bundle3) + "\nimport x"