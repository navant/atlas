"""Secret and sensitive detection. Every secret below is obviously fake and built at runtime."""
import json

import pytest

import conftest
from atlas_cli import commands, scan
from atlas_cli.errors import AtlasError

# ---------------------------------------------------------------- fake values

AWS = "AKIA" + "ABCDEFGHIJKLMNOP"
GHP = "ghp_" + "a1B2c3D4e5F6g7H8i9J0" * 2
GH_PAT = "github_pat_" + "11ABCDEFG0" + "abcdefghij_KLMNOPQRST"
SLACK = "xoxb-" + "123456789012-fakefakefake"
SK = "sk-" + "FAKEfake1234FAKEfake1234"
SK_LIVE = "sk_live_" + "FAKEfake1234FAKEfake"
AIZA = "AIza" + "FAKEfake1234FAKEfake1234FAKEfake123"
GLPAT = "glpat-" + "FAKEfake1234FAKEfake"
PEM = ("-----BEGIN " + "RSA PRIVATE KEY-----\nMIIFAKEFAKEFAKE\nZmFrZWZha2U=\n-----END " + "RSA PRIVATE KEY-----")
JWT = "eyJ" + "hbGciOiJIUzI1NiJ9" + "." + "eyJ" + "zdWIiOiJmYWtlIn0" + "." + "fakesig_value-1"
CONN = "postgres://" + "appuser:" + "pa55w0rdfake" + "@db.example.com:5432/app"
CARD = "4111 1111 " + "1111 1111"
SSN = "123-45-" + "6789"
ENTROPY = "q7Zk2Xv9Lm4Rt8Wp3Hc6Bn1J"


def kinds(text):
    return [f.kind for f in scan.find_secrets(text)]


def span(text, f):
    return text[f.start:f.end]


@pytest.mark.parametrize("value,kind", [
    (AWS, "key_prefix"), (GHP, "key_prefix"), (GH_PAT, "key_prefix"), (SLACK, "key_prefix"),
    (SK, "key_prefix"), (SK_LIVE, "key_prefix"), (AIZA, "key_prefix"), (GLPAT, "key_prefix"),
])
def test_detects_key_prefix(value, kind):
    text = f"- [fact] the key is {value} for now"
    [f] = scan.find_secrets(text)
    assert f.kind == kind and span(text, f) == value


def test_detects_private_key():
    text = f"- note\n{PEM}\n- after"
    [f] = scan.find_secrets(text)
    assert f.kind == "private_key" and span(text, f) == PEM


def test_detects_jwt():
    text = f"- bearer {JWT} here"
    [f] = scan.find_secrets(text)
    assert f.kind == "jwt" and span(text, f) == JWT


def test_detects_password_assign():
    assert kinds("- login password=" + "hunter2") == ["password_assign"]
    assert kinds("- api_key: " + "abcd1234") == ["password_assign"]
    assert kinds("- TOKEN = " + "zzzz9999") == ["password_assign"]


def test_password_assignment_span_covers_value_only():
    text = "- login password=" + "hunter2" + " ok"
    [f] = scan.find_secrets(text)
    assert span(text, f) == "hunter2"


def test_detects_conn_string():
    text = f"- db {CONN} prod"
    [f] = scan.find_secrets(text)
    assert f.kind == "conn_string" and span(text, f) == "pa55w0rdfake"


def test_detects_card_with_separators():
    text = f"- card {CARD} exp"
    [f] = scan.find_secrets(text)
    assert f.kind == "card" and span(text, f) == CARD


def test_luhn_card_detected_but_random_16_digits_not():
    assert kinds("- n " + "4111111111111111") == ["card"]
    assert kinds("- n " + "4111111111111112") == []


def test_detects_national_id():
    text = f"- ssn {SSN}"
    [f] = scan.find_secrets(text)
    assert f.kind == "national_id" and span(text, f) == SSN


def test_detects_entropy():
    text = f"- value {ENTROPY} end"
    [f] = scan.find_secrets(text)
    assert f.kind == "entropy" and span(text, f) == ENTROPY


def test_overlapping_matches_report_once():
    text = "- token=" + SK
    assert len(scan.find_secrets(text)) == 1


NORMAL_LINES = [
    "- [fact] Ticket system access: secret:ticket-token",
    "- see mail:M004 and chat:C01/17348 and file:F310 and meeting:K201",
    "- commit 0123456789abcdef0123456789abcdef01234567 fixed it",
    "- sha256 0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
    "- id 123e4567-e89b-12d3-a456-426614174000 is the request",
    "- docs at https://example.com/docs/getting-started/overview?x=1 are fine",
    "- path workspaces/alpha/Initiatives/initiative-one/brief.md holds it",
    "- path C:/Users/someone/Documents/Projects2026/Quarterly-review-notes/final",
    "- [decision] Review meeting moved to 21 Jan, room conflict. #schedule [[Initiative one]] (src: mail:M009, 2026-12-22)",
    "- 2026-12-10 to 2026-12-22 | memory.md | text | superseded_by mail:M009",
    "- slug 2026-12-22-initiative-review-notes-final is a file",
    "- supercalifragilisticexpialidocious is a plain long word",
    "- ref secret:auto-0001 and secret:db.password_prod",
]


@pytest.mark.parametrize("line", NORMAL_LINES)
def test_normal_lines_have_no_findings(line):
    assert scan.find_secrets(line) == []


def test_normal_memory_lines_have_no_findings():
    for text in (conftest.SPEC_MEMORY, conftest.SPEC_BRIEF, conftest.SPEC_HISTORY, conftest.SPEC_ME,
                 conftest.SPEC_ALPHA_JSON, conftest.SPEC_SKILL):
        assert scan.find_secrets(text) == [], text[:40]


def test_secret_reference_is_not_a_secret():
    assert scan.find_secrets("- token is secret:ticket-token") == []
    assert scan.find_secrets("- password: secret:db-prod") == []


# ---------------------------------------------------------------- sensitive words

def test_sensitive_word_case_insensitive_whole_word():
    assert scan.find_sensitive("- Salary review done", ["salary"]) == ["salary"]
    assert scan.find_sensitive("- the salaryman train", ["salary"]) == []


def test_sensitive_words_from_workspace_json(tmp_path):
    (tmp_path / "workspace.json").write_text(json.dumps({"sensitive_words": ["pricing", "margin"]}))
    assert scan.sensitive_words(tmp_path) == ["pricing", "margin"]
    assert scan.sensitive_words(None) == []
    assert scan.sensitive_words(tmp_path / "missing") == []
    (tmp_path / "workspace.json").write_text("{not json")
    assert scan.sensitive_words(tmp_path) == []


# ---------------------------------------------------------------- check_write

def test_check_write_blocks_and_never_echoes_secret():
    with pytest.raises(AtlasError) as e:
        scan.check_write("- the password=" + "hunter2")
    assert e.value.code == "secret_detected"
    assert "hunter2" not in e.value.message and "hunter2" not in str(e.value)
    assert "atlas admin secret set" in e.value.message and "secret:<name>" in e.value.message
    assert "password_assign" in e.value.message


def test_check_write_clean_text_unchanged():
    assert scan.check_write("- [fact] nothing special") == "- [fact] nothing special"


@pytest.fixture
def pricing_dir(tmp_path):
    (tmp_path / "workspace.json").write_text(json.dumps({"sensitive_words": ["pricing", "salary"]}))
    return tmp_path


def test_check_write_adds_sensitive_once_before_src(pricing_dir):
    out = scan.check_write("[fact] Pricing agreed. (src: mail:M1, 2026-12-22)", pricing_dir)
    assert out == "[fact] Pricing agreed. [sensitive] (src: mail:M1, 2026-12-22)"
    assert scan.check_write(out, pricing_dir) == out
    assert scan.check_write("[fact] Pricing agreed.", pricing_dir) == "[fact] Pricing agreed. [sensitive]"


def test_check_write_leaves_existing_sensitive_alone(pricing_dir):
    t = "[fact] salary band [sensitive]"
    assert scan.check_write(t, pricing_dir) == t


# ---------------------------------------------------------------- write paths

@pytest.fixture
def ws(root):
    commands.setup(root, ["alpha"])
    (root / "workspaces" / "alpha" / "workspace.json").write_text(
        json.dumps({"name": "alpha", "type": "personal", "sensitive_words": ["pricing"]}), encoding="utf-8")
    return root


def test_remember_blocks_secret_and_writes_nothing(ws):
    mem = ws / "workspaces" / "alpha" / "memory.md"
    before = mem.read_bytes()
    with pytest.raises(AtlasError) as e:
        commands.remember("[fact] token=" + "hunter2x", ws="alpha")
    assert e.value.code == "secret_detected"
    assert mem.read_bytes() == before


def test_remember_tags_sensitive_word_line(ws):
    r = commands.remember("[fact] Pricing agreed", ws="alpha", src="mail:M1")
    assert "[sensitive]" in r["line"] and r["line"].count("[sensitive]") == 1


def test_replace_blocks_secret_in_new_line(ws):
    commands.remember("[fact] old thing", ws="alpha")
    mem = ws / "workspaces" / "alpha" / "memory.md"
    hist = ws / "workspaces" / "alpha" / "Archive" / "history.md"
    before, hbefore = mem.read_bytes(), hist.read_bytes()
    with pytest.raises(AtlasError) as e:
        commands.replace("old thing", "[fact] password=" + "hunter2x", ws="alpha")
    assert e.value.code == "secret_detected"
    assert mem.read_bytes() == before and hist.read_bytes() == hbefore


# ---------------------------------------------------------------- scan_tree

import os
import sys

from atlas_cli import cli, config, secrets


@pytest.fixture
def two(root, memory_secrets):
    commands.setup(root, ["alpha", "beta"])
    for n in ("alpha", "beta"):
        p = root / "workspaces" / n / "workspace.json"
        p.write_text(json.dumps({"name": n, "type": "personal", "sensitive_words": ["pricing", "salary"]}),
                     encoding="utf-8")
    return root


def put(root, rel, text, newline="\n"):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text.replace("\n", newline).encode("utf-8"))
    return p


ALPHA_MEM = "workspaces/alpha/memory.md"


def test_scan_tree_moves_secret_and_rewrites_line(two):
    p = put(two, ALPHA_MEM, f"# m\n\n- [fact] the aws key is {AWS} for now\n")
    r = scan.scan_tree(ws="alpha")
    text = p.read_text(encoding="utf-8")
    assert AWS not in text and "- [fact] the aws key is secret:auto-0001 for now" in text
    assert secrets.get_secret("auto-0001", ws="alpha")["value"] == AWS
    [s] = r["secrets"]
    assert s["kind"] == "key_prefix" and s["name"] == "auto-0001" and s["line_no"] == 3
    assert s["file"].endswith("memory.md")
    assert AWS not in json.dumps(r) and AWS not in r["message"]


def test_scan_tree_second_run_is_a_noop_and_reuses_secret(two):
    p = put(two, ALPHA_MEM, f"- [fact] one {AWS}\n")
    q = put(two, "workspaces/alpha/notes.md", f"- [fact] again {AWS}\n")
    scan.scan_tree(ws="alpha")
    before = (p.read_bytes(), q.read_bytes())
    assert b"secret:auto-0001" in before[0] and b"secret:auto-0001" in before[1]
    r = scan.scan_tree(ws="alpha")
    assert r["secrets"] == [] and (p.read_bytes(), q.read_bytes()) == before
    assert secrets.list_secrets(ws="alpha")["names"] == ["auto-0001"]


def test_scan_tree_connection_string_is_stable_after_fix(two):
    p = put(two, ALPHA_MEM, f"- [fact] db {CONN}\n")
    scan.scan_tree(ws="alpha")
    once = p.read_bytes()
    assert b"pa55w0rdfake" not in once
    assert scan.scan_tree(ws="alpha")["secrets"] == [] and p.read_bytes() == once


def test_scan_tree_multiline_private_key(two):
    p = put(two, ALPHA_MEM, f"- [fact] intro\n{PEM}\n- [fact] after\n")
    scan.scan_tree(ws="alpha")
    text = p.read_text(encoding="utf-8")
    assert "MIIFAKE" not in text and "secret:auto-0001" in text and "- [fact] after" in text
    assert secrets.get_secret("auto-0001", ws="alpha")["value"] == PEM


def test_scan_tree_store_failure_leaves_file_untouched(two, monkeypatch):
    p = put(two, ALPHA_MEM, f"- [fact] key {AWS}\n")
    before = p.read_bytes()

    def boom(self, scope, name, value):
        raise AtlasError("keychain_error", "no keychain today")

    monkeypatch.setattr(secrets.MemoryBackend, "put", boom)
    r = scan.scan_tree(ws="alpha")
    assert p.read_bytes() == before
    [err] = r["errors"]
    assert err["file"].endswith("memory.md") and "no keychain today" in err["error"]
    assert AWS not in json.dumps(r)


def test_scan_tree_never_writes_value_to_history_or_db(two):
    h = put(two, "workspaces/alpha/Archive/history.md",
            f"---\ntitle: h\ntype: history\n---\n- 2026-12-01 to 2026-12-02 | memory.md | key {AWS} | replaced by user\n")
    put(two, ALPHA_MEM, f"- [fact] key {SLACK}\n")
    scan.scan_tree()
    assert AWS.encode() not in h.read_bytes() and b"secret:auto-" in h.read_bytes()
    for dirpath, _d, fns in os.walk(config.local_dir()):
        for fn in fns:
            blob = open(os.path.join(dirpath, fn), "rb").read()
            assert AWS.encode() not in blob and SLACK.encode() not in blob, fn
    for dirpath, _d, fns in os.walk(two):
        for fn in fns:
            blob = open(os.path.join(dirpath, fn), "rb").read()
            assert AWS.encode() not in blob and SLACK.encode() not in blob, fn


def test_scan_tree_adds_sensitive_tag_once(two):
    p = put(two, ALPHA_MEM, "- [fact] Salary band is set (src: mail:M1, 2026-12-22)\n"
                            "- [fact] pricing known [sensitive]\n- plain\n")
    r = scan.scan_tree(ws="alpha")
    lines = p.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "- [fact] Salary band is set [sensitive] (src: mail:M1, 2026-12-22)"
    assert lines[1] == "- [fact] pricing known [sensitive]" and lines[2] == "- plain"
    [t] = r["tagged"]
    assert t["line_no"] == 1 and t["words"] == ["salary"]
    assert scan.scan_tree(ws="alpha")["tagged"] == []
    assert p.read_text(encoding="utf-8").count("[sensitive]") == 2


def test_scan_tree_does_not_tag_in_sensitive_files_or_non_bullets(two):
    a = put(two, "workspaces/alpha/secretfile.md", "---\nsensitive: true\n---\n- [fact] salary list\n")
    b = put(two, "workspaces/alpha/AGENTS.md", "# Rules\n\nNever store salary details here.\n")
    ba, bb = a.read_bytes(), b.read_bytes()
    assert scan.scan_tree(ws="alpha")["tagged"] == []
    assert a.read_bytes() == ba and b.read_bytes() == bb


def test_scan_tree_dry_run_changes_nothing(two):
    p = put(two, ALPHA_MEM, f"- [fact] key {AWS}\n- [fact] salary x\n")
    before = p.read_bytes()
    r = scan.scan_tree(ws="alpha", fix=False)
    assert p.read_bytes() == before
    assert r["secrets"][0]["name"] is None and len(r["tagged"]) == 1
    assert secrets.list_secrets(ws="alpha")["names"] == []
    assert AWS not in json.dumps(r)


def test_scan_tree_keeps_crlf(two):
    p = put(two, ALPHA_MEM, f"# m\n\n- [fact] key {AWS}\n- [fact] salary x\n", newline="\r\n")
    scan.scan_tree(ws="alpha")
    data = p.read_bytes()
    assert data.count(b"\r\n") == data.count(b"\n") and b"secret:auto-0001" in data


def test_scan_tree_skips_atlas_dir_and_reports_non_utf8(two):
    inner = put(two, "workspaces/alpha/.atlas/ledger/x.md", f"- key {AWS}\n")
    bad = two / "workspaces" / "alpha" / "bad.md"
    bad.write_bytes(b"- caf\xe9 broken\n")
    ib, bb = inner.read_bytes(), bad.read_bytes()
    r = scan.scan_tree(ws="alpha")
    assert inner.read_bytes() == ib and bad.read_bytes() == bb
    assert [e["file"].endswith("bad.md") for e in r["errors"]] == [True]
    assert r["secrets"] == []


def test_scan_tree_skips_big_files(two):
    big = two / "workspaces" / "alpha" / "big.md"
    big.write_bytes(b"- x\n" * (1_300_000))  # over 5 MB
    r = scan.scan_tree(ws="alpha")
    assert r["errors"] == []


def test_scan_tree_clean_sample_workspace_reports_nothing(sample, memory_secrets):
    r = scan.scan_tree()
    assert r["secrets"] == [] and r["tagged"] == [] and r["errors"] == []
    assert r["files_scanned"] >= 6


def test_scan_tree_scopes_secret_to_its_workspace(two):
    put(two, ALPHA_MEM, f"- [fact] a {AWS}\n")
    put(two, "self/memory.md", f"- [fact] s {SLACK}\n")
    r = scan.scan_tree()
    assert len(r["secrets"]) == 2
    assert secrets.get_secret("auto-0001", ws="alpha")["value"] == AWS
    assert secrets.get_secret("auto-0001")["value"] == SLACK
    with pytest.raises(AtlasError):
        secrets.get_secret("auto-0001", ws="beta")


def test_scan_tree_unknown_workspace_errors(two):
    with pytest.raises(AtlasError) as e:
        scan.scan_tree(ws="nope")
    assert e.value.code == "workspace_not_found"


def test_scan_tree_reindexes_touched_files(two):
    put(two, ALPHA_MEM, f"- [fact] zebra key {AWS}\n")
    scan.scan_tree(ws="alpha")
    hits = commands.search("zebra", ws="alpha")["hits"]
    assert len(hits) == 1 and "secret:auto-0001" in hits[0]["raw"] and AWS not in hits[0]["raw"]


def test_cli_scan_json_has_no_values(two, capsys):
    put(two, ALPHA_MEM, f"- [fact] key {AWS}\n")
    code = cli.main(["admin", "scan", "--json", "--dry-run"])
    out = capsys.readouterr().out
    assert code == 0 and AWS not in out and json.loads(out)["secrets"][0]["kind"] == "key_prefix"
    code = cli.main(["admin", "scan"])
    out = capsys.readouterr().out
    assert code == 0 and AWS not in out and "memory.md:1 key_prefix" in out.replace("\\", "/")


def test_scan_tree_fresh_setup_templates_are_clean(two):
    r = scan.scan_tree()
    assert r["secrets"] == [] and r["tagged"] == [] and r["errors"] == []
    assert scan.find_secrets("- Use `atlas secret set` and write `secret:<name>`.") == []
