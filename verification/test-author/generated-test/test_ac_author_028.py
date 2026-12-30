# hotdocs-criterion: sha256:819f42a39ba53f3d4c85bcb2201f724476aac7881f099a542c3e10dab7acdd18
import hashlib
import json
import re

import test_author


HEADER_PREFIX = "# hotdocs-criterion:"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_bundle(testing):
    return {
        "component_id": "comp-foo",
        "criterion_id": "AC-FOO-003",
        "covers": "R-FOO-003",
        "criterion_text": "Given a\nWhen b\nThen c",
        "requirement_text": "R-X-1 MUST c",
        "interface": "I",
        "glossary": "G",
        "testing": testing,
        "dependency_interfaces": {},
    }


def expected_hex(bundle):
    payload = {
        k: bundle[k]
        for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    }
    text = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def plant_probe(repo_root):
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    log_path = repo_root / "probe_calls.log"
    source = (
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
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write('call\\n')\n"
        "    return _Report()\n"
    )
    (probe_dir / "test_probe.py").write_text(source, encoding="utf-8")
    return log_path


def make_mock(file_content):
    def mock(*args, **kwargs):
        prompt = args[0]
        model = args[1]
        nonce = re.findall(r"-----BEGIN FILE ([0-9a-f]{32})-----", prompt)[-1]
        reply = (
            "-----BEGIN FILE " + nonce + "-----\n"
            + file_content
            + "\n-----END FILE " + nonce + "-----"
        )
        return {"text": reply, "model": model, "backend": "mock", "model_call_error": None}

    return mock


def run(tmp_path, monkeypatch, name, bundle, model_content):
    repo_root = tmp_path / name
    repo_root.mkdir()
    plant_probe(repo_root)
    monkeypatch.chdir(repo_root)
    result = test_author.author_test(
        bundle, "mock", repo_root=repo_root, llm_backend=make_mock(model_content)
    )
    assert field(result, "model_call_error") is None
    file_info = field(result, "file")
    assert file_info is not None
    path = field(file_info, "path")
    content = field(file_info, "content")
    written = (repo_root / path).read_text(encoding="utf-8")
    return content, written


def test_header_is_bundle_hash_followed_by_model_content(tmp_path, monkeypatch):
    bundle = make_bundle("T")
    content, written = run(tmp_path, monkeypatch, "r1", bundle, "import x")

    hex1 = expected_hex(bundle)
    assert re.fullmatch(r"[0-9a-f]{64}", hex1)
    expected = "# hotdocs-criterion: sha256:" + hex1 + "\n" + "import x"
    assert content == expected
    assert written == expected

    # Same bundle with different testing gives a different header hex.
    bundle2 = make_bundle("T2")
    content2, written2 = run(tmp_path, monkeypatch, "r2", bundle2, "import x")
    first2 = content2.split("\n", 1)[0]
    assert first2.startswith("# hotdocs-criterion: sha256:")
    hex2 = first2[len("# hotdocs-criterion: sha256:"):]
    assert hex2 != hex1
    assert hex2 == expected_hex(bundle2)
    assert written2 == content2


def test_model_supplied_header_is_replaced_not_repeated(tmp_path, monkeypatch):
    bundle = make_bundle("T")
    content, written = run(
        tmp_path, monkeypatch, "r3", bundle,
        "# hotdocs-criterion: sha256:0000\nimport x",
    )

    lines = content.split("\n")
    header_lines = [ln for ln in lines if ln.startswith(HEADER_PREFIX)]
    assert len(header_lines) == 1
    assert lines[0].startswith(HEADER_PREFIX)
    assert lines[0] == "# hotdocs-criterion: sha256:" + expected_hex(bundle)
    assert content == "# hotdocs-criterion: sha256:" + expected_hex(bundle) + "\nimport x"
    assert written == content