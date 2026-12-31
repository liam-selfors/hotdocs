# hotdocs-criterion: sha256:64d4f67fb1c2686d9d2bb0d027fdc5b8eca911eb9b3d1afd98f3fa6c8c535b53
import os
import re
from pathlib import Path, PurePosixPath

import pytest

import test_author


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _plant_probe_stand_in(repo_root, log_path):
    source = (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "        self.tests_run = 1\n"
        "        self.tests_reached = 1\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': self.findings,\n"
        "                'tests_run': self.tests_run, 'tests_reached': self.tests_reached}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as f:\n"
        "        f.write('probe\\n')\n"
        "    return _Report()\n"
    )
    target = repo_root / "gen" / "test-probe" / "test_probe.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(source)


TEST_BODY = "def test_something():\n    assert True\n"


def _mock_backend(prompt, model, *args, **kwargs):
    nonce = re.findall(r"-----BEGIN FILE ([0-9a-f]{32})-----", prompt)[-1]
    text = (
        "-----BEGIN FILE " + nonce + "-----\n"
        + TEST_BODY
        + "\n-----END FILE " + nonce + "-----"
    )
    return {"text": text, "model": model, "backend": "mock", "model_call_error": None}


@pytest.mark.parametrize(
    "component_id,slug,criterion_id,filename",
    [
        ("comp-widget-maker", "widget-maker", "AC-WIDGET-MAKER-006", "test_ac_widget_maker_006.py"),
        ("comp-foo", "foo", "AC-FOO-003", "test_ac_foo_003.py"),
    ],
)
def test_output_written_only_under_verification_generated_test(
    tmp_path, monkeypatch, component_id, slug, criterion_id, filename
):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "probe_calls.log"
    _plant_probe_stand_in(repo_root, log_path)
    monkeypatch.chdir(repo_root)

    bundle = {
        "component_id": component_id,
        "criterion_id": criterion_id,
        "covers": criterion_id.replace("AC-", "R-", 1),
        "criterion_text": "Given x\nWhen y\nThen z",
        "requirement_text": "The thing MUST do z.",
        "interface": "",
        "glossary": "",
        "dependency_interfaces": {},
    }

    result = test_author.author_test(bundle, "mock", repo_root=repo_root, llm_backend=_mock_backend)

    assert field(result, "model_call_error") is None
    file_info = field(result, "file")
    assert file_info is not None
    path = file_info["path"] if isinstance(file_info, dict) else getattr(file_info, "path")

    # The probe stand-in ran (the test was accepted through it).
    assert log_path.is_file()
    assert log_path.read_text().splitlines().count("probe") >= 1

    # The path is relative, directly under verification/<slug>/generated-test/.
    posix = PurePosixPath(str(path).replace(os.sep, "/"))
    assert not posix.is_absolute()
    assert posix.parts[0] == "verification"
    assert posix.parts[0] != "gen"
    assert posix.parent == PurePosixPath("verification") / slug / "generated-test"
    assert posix.name == filename
    assert "compiled" not in posix.parts
    assert str(posix) == "verification/" + slug + "/generated-test/" + filename

    # The file actually exists there under repo_root.
    written = repo_root / Path(*posix.parts)
    assert written.is_file()
    assert written.resolve().parent == (repo_root / "verification" / slug / "generated-test").resolve()

    # Nothing under gen/<component>/ and nothing in criterion-compiler's directory.
    assert not (repo_root / "gen" / slug).exists()
    assert not (repo_root / "verification" / slug / "compiled").exists()

    # The only file under verification/ is the one written file.
    verification_files = [p for p in (repo_root / "verification").rglob("*") if p.is_file()]
    assert [p.resolve() for p in verification_files] == [written.resolve()]

    # Nothing new under gen/ besides the planted stand-in (and any bytecode cache).
    gen_files = [
        p.relative_to(repo_root).as_posix()
        for p in (repo_root / "gen").rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    ]
    assert gen_files == ["gen/test-probe/test_probe.py"]