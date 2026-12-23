"""Fixes from the milestone 2 integration review. Every fake secret is built at runtime."""
import json
import os

import pytest

from atlas_cli import commands, ledger, mcp_server, scan, secrets
from atlas_cli.errors import AtlasError

PW = "hunter2" + "Xq9"
AWS_SECRET = "wJalrXUtnFEMI/K7MDENG/" + "bPxRfiCYEXAMPLEKEY"
SK_TEST = "sk_" + "test_" + "4eC39HqLyjWDarjtT1zdp7dc"
SLACK_HOOK = "https://hooks.slack.com/" + "services/T024BE7LD/B01ABCDEF12/aB3dE5fG7hI9jK1lM3nO5pQ7"
BEARER = "Authorization: Bearer " + "7f3a9c2b8e1d4f6a0b5c7e9d2a4f6b8c"
HEX64 = "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"
GRAPH_ID = "AAMkADk0ZWYwNjFmLTAxNDQtNDk3Ny1iZWJkLTQ1MjYzMTAwYjQ2ZgBGAAAAAAC"


@pytest.fixture
def alpha(sample, memory_secrets):
    return sample / "workspaces" / "alpha"


def read(p):
    return p.read_text(encoding="utf-8")


# ---------------------------------------------------------------- critical 1: src and section

def test_src_with_password_is_blocked_and_not_written(alpha):
    with pytest.raises(AtlasError) as e:
        commands.remember("Budget doc", src=f"url:https://admin:{PW}@x.example.com", ws="alpha")
    assert e.value.code == "secret_detected" and PW not in e.value.message
    assert PW not in read(alpha / "memory.md")


def test_section_with_secret_or_newline_is_blocked(alpha):
    with pytest.raises(AtlasError):
        commands.remember("note", ws="alpha", section=f"password={PW}")
    with pytest.raises(AtlasError) as e:
        commands.remember("note", ws="alpha", section="Facts\n- injected line")
    assert e.value.code == "bad_section"
    assert "injected" not in read(alpha / "memory.md")


def test_connector_ref_with_long_id_is_a_valid_src(alpha):
    r = commands.remember("Budget approved", src=f"mail:{GRAPH_ID}", ws="alpha")
    assert r["status"] == "added" and GRAPH_ID in read(alpha / "memory.md")


# ---------------------------------------------------------------- critical 2: ledger fields

@pytest.mark.parametrize("field,value", [
    ("hash", f"password={PW}"), ("by", f"token={PW}"), ("modified", f"password={PW}")])
def test_ledger_fields_with_secrets_are_blocked(alpha, field, value):
    with pytest.raises(AtlasError) as e:
        ledger.record("mail:M1", "ok", ws="alpha", **{field: value})
    assert e.value.code == "secret_detected" and PW not in e.value.message


def test_ledger_ref_with_password_is_blocked(alpha):
    with pytest.raises(AtlasError):
        ledger.record(f"url:https://u:{PW}@h.example.com", "ok", ws="alpha")
    assert not list((alpha / ".atlas").glob("ledger/*.jsonl")) or PW not in "".join(
        read(p) for p in (alpha / ".atlas").glob("ledger/*.jsonl"))


def test_ledger_accepts_long_graph_ref(alpha):
    assert ledger.record(f"mail:{GRAPH_ID}", "fine", ws="alpha")["ok"]


# ---------------------------------------------------------------- important 3: forget and update

def test_delete_and_update_refuse_a_line_that_holds_a_secret(alpha):
    with open(alpha / "memory.md", "a", encoding="utf-8") as f:
        f.write(f"- db password={PW}Legacy\n")
    for call in (lambda: commands.forget("db password", ws="alpha"),
                 lambda: commands.replace("db password", "- db password: rotated", ws="alpha")):
        with pytest.raises(AtlasError) as e:
            call()
        assert e.value.code == "secret_in_file" and PW not in e.value.message
    assert PW not in read(alpha / "Archive" / "history.md")


def test_ambiguous_match_message_redacts_secrets(alpha):
    with open(alpha / "memory.md", "a", encoding="utf-8") as f:
        f.write(f"- dupe key password={PW}One\n- dupe key two\n")
    with pytest.raises(AtlasError) as e:
        commands.forget("dupe key", ws="alpha")
    assert PW not in e.value.message


# ---------------------------------------------------------------- important 4 and 5: detector

@pytest.mark.parametrize("text", [
    f"AWS_SECRET_ACCESS_KEY={AWS_SECRET}", AWS_SECRET, SK_TEST, SLACK_HOOK, BEARER,
    f"api_secret={HEX64}", "the wifi password is Tr0ub4dor&3", f"client_secret: {PW}",
])
def test_detector_catches_real_world_secrets(text):
    assert scan.find_secrets(text), text


@pytest.mark.parametrize("text", [
    "API token: needed before Friday", "Password: reset by IT on Monday",
    "token = rotate quarterly per policy",
    f"- Budget (src: mail:{GRAPH_ID}, 2026-12-18)",
    "- Thread (src: chat:19:meeting_NjA5ZTk2ZmQtYzI2Ny00NWQ1@thread.v2, 2026-12-18)",
    "- Doc (src: file:1A2b3C4d5E6f7G8h9I0jKlMnOpQrStUvWxYz, 2026-12-18)",
    "See https://contoso.sharepoint.com/sites/x/Shared%20Documents/Q3Budget2026Final.xlsx for it",
    "- [[Some Long Title With Words]] and secret:ticket-token",
])
def test_detector_leaves_ordinary_text_alone(text):
    assert scan.find_secrets(text) == [], text


def test_keyed_secret_still_found_inside_src_tail():
    assert scan.find_secrets(f"- x (src: url:https://a:{PW}@h.example.com, 2026-12-18)")


# ---------------------------------------------------------------- important 6: spans keep the label

def test_scan_replaces_only_the_value(alpha):
    with open(alpha / "memory.md", "a", encoding="utf-8") as f:
        f.write(f"- api_key={AWS_SECRET}\n- db password={PW}Legacy\n")
    scan.scan_tree(ws="alpha")
    text = read(alpha / "memory.md")
    assert "api_key=secret:auto-" in text and "db password=secret:auto-" in text
    assert AWS_SECRET not in text and PW not in text


# ---------------------------------------------------------------- important 7: concurrent edit

def test_scan_does_not_overwrite_a_file_edited_while_scanning(alpha, monkeypatch):
    with open(alpha / "memory.md", "a", encoding="utf-8") as f:
        f.write(f"- cloud key AKIA{'ABCDEFGHIJKLMNOP'}\n")
    real = secrets.store_auto

    def racing(value, ws=None):
        name = real(value, ws=ws)
        with open(alpha / "memory.md", "a", encoding="utf-8") as f:
            f.write("- written by someone else meanwhile\n")
        return name

    monkeypatch.setattr(secrets, "store_auto", racing)
    res = scan.scan_tree(ws="alpha")
    assert "written by someone else meanwhile" in read(alpha / "memory.md")
    assert any("changed" in e["error"] for e in res["errors"])


# ---------------------------------------------------------------- important 8: store_auto never overwrites

def test_store_auto_never_overwrites_an_existing_name(sample, memory_secrets, monkeypatch):
    memory_secrets[("self", "auto-0001")] = "first-value"
    monkeypatch.setattr(secrets.MemoryBackend, "names", lambda self, scope: [])
    name = secrets.store_auto("second-value", ws=None)
    assert name != "auto-0001"
    assert memory_secrets[("self", "auto-0001")] == "first-value"


# ---------------------------------------------------------------- important 11 and 12: MCP

def test_mcp_option_values_starting_with_dash_are_passed(monkeypatch):
    monkeypatch.setenv("ATLAS_MCP_SECRETS", "1")
    tool = next(t for t in mcp_server.build_tools() if t["name"] == "atlas_admin_secret_set")
    argv = mcp_server.build_argv(tool, {"name": "x", "value": "-abcDEF123"})
    assert "--value=-abcDEF123" in argv


def test_mcp_hides_secret_read_write_tools_by_default(monkeypatch):
    monkeypatch.delenv("ATLAS_MCP_SECRETS", raising=False)
    names = {t["name"] for t in mcp_server.build_tools()}
    assert {"atlas_admin_secret_get", "atlas_admin_secret_set", "atlas_admin_secret_rm"}.isdisjoint(names)
    assert "atlas_admin_secret_list" in names
    monkeypatch.setenv("ATLAS_MCP_SECRETS", "1")
    assert "atlas_admin_secret_get" in {t["name"] for t in mcp_server.build_tools()}


# ---------------------------------------------------------------- important 9: Windows blob size

@pytest.mark.skipif(os.name != "nt" or not os.environ.get("ATLAS_TEST_REAL_KEYCHAIN"), reason="real Windows keychain only")
def test_windows_stores_a_2048_bit_pem_sized_value(monkeypatch):
    monkeypatch.delenv("ATLAS_SECRET_BACKEND", raising=False)
    be = secrets.WindowsBackend()
    value = "x" * 1750
    be.put("atlas-test-scope", "pem", value)
    try:
        assert be.get("atlas-test-scope", "pem") == value
    finally:
        be.delete("atlas-test-scope", "pem")
