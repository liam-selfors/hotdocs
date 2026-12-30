# hotdocs-criterion: sha256:6dc7980e1a937dc48e7a7213771609c98f86f6c87c448334c8c4a017eefbe1e2
import re

import test_author


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _plant_probe_stand_in(repo_root, log_path):
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {\"ok\": self.ok, \"findings\": self.findings}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(" + repr(str(log_path)) + ", \"a\") as f:\n"
        "        f.write(\"call\\n\")\n"
        "    return _Report()\n"
    )
    (probe_dir / "test_probe.py").write_text(source)


def _bundle():
    return {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget\nWhen it is made\nThen it exists",
        "requirement_text": "R-WIDGET-MAKER-001 The maker MUST make widgets.",
        "interface": "make_widget() -> dict",
        "glossary": "",
        "dependency_interfaces": {},
    }


def test_backend_never_receives_seed_keyword(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)

    probe_log = tmp_path / "probe_calls.log"
    _plant_probe_stand_in(repo_root, probe_log)

    calls = []

    def spy_backend(*args, **kwargs):
        calls.append((args, dict(kwargs)))
        prompt = args[0] if args else kwargs.get("prompt", "")
        model = args[1] if len(args) > 1 else kwargs.get("model")
        nonce = re.findall(r"-----BEGIN FILE ([0-9a-f]{32})-----", prompt)[-1]
        reply = (
            "-----BEGIN FILE " + nonce + "-----\n"
            "def test_placeholder():\n"
            "    assert True\n"
            "-----END FILE " + nonce + "-----"
        )
        return {
            "text": reply,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    result = test_author.author_test(
        _bundle(), "mock", 7, repo_root=repo_root, llm_backend=spy_backend
    )

    assert field(result, "model_call_error") is None
    assert calls, "the backend was never called"

    for args, kwargs in calls:
        assert len(args) == 2, (
            "backend must receive exactly prompt and model positionally, got "
            + repr(args)
        )
        assert isinstance(args[0], str)
        assert args[1] == "mock"
        assert "seed" not in kwargs, (
            "seed must never be forwarded to the backend, got kwargs "
            + repr(kwargs)
        )