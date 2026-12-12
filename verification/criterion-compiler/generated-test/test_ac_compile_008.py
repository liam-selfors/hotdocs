# hotdocs-criterion: sha256:ed082467a471697ecebd17473b31cc043127c97681be7e4af7979d6366fb70ee
"""AC-COMPILE-008: compile-criteria makes no outbound network calls.

Given any component's acceptance/ and interface/ content, valid or invalid,
when compile-criteria runs under a network-disabled sandbox, compilation
completes (successfully or with a compile error) with no outbound network
calls of any kind.
"""

import socket
from pathlib import Path

import pytest

import criterion_compiler


class NetworkAttempt(Exception):
    """Raised by the sandbox whenever anything tries to reach the network."""


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture
def network_log(monkeypatch):
    """Disable networking; record every attempt that is made."""
    attempts = []

    def blocked(kind):
        def _blocked(*args, **kwargs):
            attempts.append(kind + " " + repr(args[1:] if args else args))
            raise NetworkAttempt("network disabled in sandbox: " + kind)

        return _blocked

    monkeypatch.setattr(socket.socket, "connect", blocked("socket.connect"))
    monkeypatch.setattr(socket.socket, "connect_ex", blocked("socket.connect_ex"))
    monkeypatch.setattr(socket.socket, "sendto", blocked("socket.sendto"))
    monkeypatch.setattr(socket, "create_connection", blocked("socket.create_connection"))
    monkeypatch.setattr(socket, "getaddrinfo", blocked("socket.getaddrinfo"))
    monkeypatch.setattr(socket, "gethostbyname", blocked("socket.gethostbyname"))
    return attempts


COMPONENT_MD = (
    "---\n"
    "id: comp-widget\n"
    "title: Widget\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "depends_on: []\n"
    "sealed: true\n"
    "source_path: legacy/widget/\n"
    "---\n"
    "\n"
    "# Widget\n"
    "\n"
    "A tiny fixture component.\n"
)

LIBRARY_MD = (
    "# Library\n"
    "\n"
    "```\n"
    "make_widget(text: str) -> Widget\n"
    "```\n"
)

WIDGET_TYPE_MD = (
    "# `Widget`\n"
    "\n"
    "```json\n"
    '{"name": "hi", "size": 3}\n'
    "```\n"
)


def _requirement(rid):
    return "# " + rid + "\n\n**" + rid + "** — The widget MUST behave.\n"


def _acceptance(aid, rid, steps):
    return (
        "# " + aid + "\n"
        "\n"
        "Covers: " + rid + "\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n" + steps + "```\n"
    )


VALID_STEPS = (
    'Given a payload is "hi"\n'
    'When make_widget is invoked with {"text": payload}\n'
    'Then name equals "hi"\n'
)

UNMATCHED_STEPS = (
    'Given a payload is "hi"\n'
    "When a wizard appears\n"
    'Then name equals "hi"\n'
)

UNRESOLVED_STEPS = (
    'Given a payload is "hi"\n'
    'When summon_dragon is invoked with {"text": payload}\n'
    'Then name equals "hi"\n'
)

EXPRESSION_STEPS = (
    "Given a payload is 1 + 2\n"
    "When make_widget is invoked with {\"text\": payload.x}\n"
    "Then name equals missing_name\n"
)


def _build_corpus(repo_root, criteria):
    comp = repo_root / "specs" / "components" / "widget"
    (comp / "requirements").mkdir(parents=True)
    (comp / "acceptance").mkdir(parents=True)
    (comp / "interface" / "data").mkdir(parents=True)
    (comp / "component.md").write_text(COMPONENT_MD, encoding="utf-8")
    (comp / "constraints.md").write_text("# Constraints\n\nNone.\n", encoding="utf-8")
    (comp / "interface" / "library.md").write_text(LIBRARY_MD, encoding="utf-8")
    (comp / "interface" / "data" / "Widget.md").write_text(WIDGET_TYPE_MD, encoding="utf-8")
    for n, steps in enumerate(criteria, start=1):
        rid = "R-WIDGET-00" + str(n)
        aid = "AC-WIDGET-00" + str(n)
        (comp / "requirements" / (rid + ".md")).write_text(_requirement(rid), encoding="utf-8")
        (comp / "acceptance" / (aid + ".md")).write_text(
            _acceptance(aid, rid, steps), encoding="utf-8"
        )
    (repo_root / "specs" / "glossary.md").write_text("# Glossary\n\n", encoding="utf-8")
    return repo_root


CORPORA = {
    "valid": [VALID_STEPS],
    "invalid": [UNMATCHED_STEPS, UNRESOLVED_STEPS, EXPRESSION_STEPS],
    "mixed": [VALID_STEPS, UNMATCHED_STEPS, UNRESOLVED_STEPS, EXPRESSION_STEPS],
}


@pytest.mark.parametrize("corpus", sorted(CORPORA))
def test_compile_library_makes_no_network_calls(tmp_path, monkeypatch, network_log, corpus):
    repo_root = _build_corpus(tmp_path / "repo", CORPORA[corpus])
    monkeypatch.chdir(tmp_path)

    reports = []
    for component_id in ("comp-widget", "widget"):
        out_dir = tmp_path / ("out-" + component_id)
        try:
            report = criterion_compiler.compile(
                component_id, repo_root, target="pytest", out_dir=out_dir
            )
        except NetworkAttempt:
            raise
        except Exception:
            # An unknown-id form may be rejected; that is not a network call.
            continue
        reports.append(report)

    assert network_log == [], "outbound network attempted: " + repr(network_log)
    assert reports, "compile() never completed with a CompileReport for either id form"
    for report in reports:
        assert field(report, "gate_version") == criterion_compiler.GATE_VERSION
        outputs = field(report, "outputs")
        for entry in outputs:
            assert field(entry, "status") in ("compiled", "error")


@pytest.mark.parametrize("corpus", sorted(CORPORA))
def test_compile_criteria_cli_makes_no_network_calls(tmp_path, monkeypatch, network_log, corpus):
    repo_root = _build_corpus(tmp_path / "repo", CORPORA[corpus])
    monkeypatch.chdir(tmp_path)

    codes = []
    for component_id in ("comp-widget", "widget"):
        out_dir = tmp_path / ("cli-out-" + component_id)
        code = criterion_compiler.main(
            [
                component_id,
                "--target=pytest",
                "--out=" + str(out_dir),
                "--repo-root=" + str(repo_root),
            ]
        )
        codes.append(code)

    assert network_log == [], "outbound network attempted: " + repr(network_log)
    for code in codes:
        assert code in (0, 1, 2)
    assert any(code in (0, 1) for code in codes), (
        "compile-criteria never ran a compilation: " + repr(codes)
    )
    if corpus == "valid":
        assert 0 in codes or 1 in codes
    else:
        assert 1 in codes, "invalid criteria must end in a compile error: " + repr(codes)


@pytest.mark.parametrize(
    "steps",
    [VALID_STEPS, UNMATCHED_STEPS, UNRESOLVED_STEPS, EXPRESSION_STEPS],
    ids=["valid", "unmatched", "unresolved", "expression"],
)
@pytest.mark.parametrize("with_surface", [True, False], ids=["surface", "no-surface"])
def test_compile_criterion_makes_no_network_calls(network_log, steps, with_surface):
    criterion = criterion_compiler.ParsedCriterion(
        criterion_id="AC-WIDGET-001",
        covers="R-WIDGET-001",
        kind="compiled",
        gherkin=steps,
        file="specs/components/widget/acceptance/AC-WIDGET-001.md",
    )
    if with_surface:
        surface = criterion_compiler.InterfaceSurface(
            functions={"make_widget": ["text"]},
            types={"Widget": ["name", "size"]},
            module_name="widget",
        )
        result = criterion_compiler.compile_criterion(criterion, surface)
    else:
        result = criterion_compiler.compile_criterion(criterion)

    assert network_log == [], "outbound network attempted: " + repr(network_log)
    status = field(result, "status")
    assert status in ("compiled", "error")
    if status == "compiled":
        assert isinstance(field(result, "source"), str)
    else:
        assert isinstance(field(result, "message"), str)