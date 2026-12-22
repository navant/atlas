import json

import pytest

from atlas_cli import cli, commands, config, db, ledger, scan
from atlas_cli.errors import AtlasError


@pytest.fixture(autouse=True)
def who(monkeypatch):
    monkeypatch.setenv("ATLAS_PERSON", "ana")
    monkeypatch.delenv("ATLAS_BOT", raising=False)


def _ledger_dir(sample, ws="alpha"):
    return sample / "workspaces" / ws / ".atlas" / "ledger"


def _rows(where="1=1", args=()):
    conn = db.connect()
    try:
        return [dict(r) for r in conn.execute(f"select * from ledger where {where}", args)]
    finally:
        conn.close()


def _reindex(sample):
    conn = db.connect()
    try:
        db.reindex(conn, sample)
    finally:
        conn.close()


# ---------------------------------------------------------------- record

def test_record_appends_jsonl_line_with_expected_keys(sample):
    res = ledger.record("mail:M004", "Budget cut to two sessions.", ws="alpha",
                        modified="2026-12-18T10:00:00Z", hash="abc")
    assert res["ok"] and res["ref"] == "mail:M004"
    path = _ledger_dir(sample) / "ana.jsonl"
    assert res["path"] == str(path)
    [line] = path.read_text(encoding="utf-8").splitlines()
    row = json.loads(line)
    assert list(row) == ["ref", "modified", "hash", "read_at", "read_by", "summary"]
    assert row["ref"] == "mail:M004" and row["modified"] == "2026-12-18T10:00:00Z" and row["hash"] == "abc"
    assert row["read_at"].endswith("Z") and row["read_by"] == "ana"
    ledger.record("mail:M005", "Second.", ws="alpha")
    row2 = json.loads(path.read_text(encoding="utf-8").splitlines()[1])
    assert row2["modified"] is None and row2["hash"] is None


def test_record_uses_person_and_bot_env(sample, monkeypatch):
    monkeypatch.setenv("ATLAS_PERSON", "Bob Smith!")
    monkeypatch.setenv("ATLAS_BOT", "bot-b")
    ledger.record("file:F1", "A file.", ws="alpha")
    path = _ledger_dir(sample) / "Bob_Smith_.jsonl"
    assert json.loads(path.read_text(encoding="utf-8"))["read_by"] == "bot-b"
    ledger.record("file:F2", "Another.", ws="alpha", by="explicit")
    assert json.loads(path.read_text(encoding="utf-8").splitlines()[1])["read_by"] == "explicit"


def test_record_collapses_whitespace_and_truncates(sample):
    ledger.record("mail:M1", "  one\ttwo\n three \r\n four  ", ws="alpha")
    ledger.record("mail:M2", "x" * 900, ws="alpha")
    rows = [json.loads(l) for l in (_ledger_dir(sample) / "ana.jsonl").read_text(encoding="utf-8").splitlines()]
    assert rows[0]["summary"] == "one two three four"
    assert len(rows[1]["summary"]) == 500 and rows[1]["summary"].endswith("...")


def test_record_bad_ref_and_empty_summary(sample):
    for bad in ("nocolon", "Mail:M1", "mail:", "mail:a b", ""):
        with pytest.raises(AtlasError) as e:
            ledger.record(bad, "ok", ws="alpha")
        assert e.value.code == "bad_ref"
    for empty in ("", "   \n\t "):
        with pytest.raises(AtlasError) as e:
            ledger.record("mail:M1", empty, ws="alpha")
        assert e.value.code == "empty_summary"
    assert not (_ledger_dir(sample) / "ana.jsonl").exists()


def test_record_calls_scan_hook(sample, monkeypatch):
    seen = []
    monkeypatch.setattr(scan, "check_write", lambda t: seen.append(t) or t.replace("foo", "bar"))
    ledger.record("mail:M1", "foo happened", ws="alpha")
    assert seen == ["foo happened"]
    assert json.loads((_ledger_dir(sample) / "ana.jsonl").read_text(encoding="utf-8"))["summary"] == "bar happened"

    def block(text):
        raise AtlasError("secret_blocked", "no")
    monkeypatch.setattr(scan, "check_write", block)
    with pytest.raises(AtlasError):
        ledger.record("mail:M2", "x", ws="alpha")
    assert len((_ledger_dir(sample) / "ana.jsonl").read_text(encoding="utf-8").splitlines()) == 1


def test_record_indexes_into_ledger_table(sample):
    ledger.record("mail:M004", "Budget cut.", ws="alpha", hash="h1")
    [row] = _rows()
    assert (row["ref"], row["workspace"], row["person"], row["hash"], row["summary"]) == \
        ("mail:M004", "alpha", "ana", "h1", "Budget cut.")
    ledger.record("mail:M005", "More.", ws="alpha")
    assert len(_rows()) == 2  # re-ingest replaces, never duplicates


def test_record_self_and_team_levels(sample, tmp_path):
    commands.add("team-one", type="team", path=tmp_path / "shared", members=["a"])
    ledger.record("mail:S1", "In self.")
    ledger.record("mail:T1", "In team.", ws="team-one")
    assert (sample / "self" / ".atlas" / "ledger" / "ana.jsonl").exists()
    assert (tmp_path / "shared" / ".atlas" / "ledger" / "ana.jsonl").exists()
    assert {r["ref"]: r["workspace"] for r in _rows()} == {"mail:S1": "self", "mail:T1": "team:team-one"}


def test_reindex_skips_corrupt_jsonl_lines(sample):
    ledger.record("mail:M1", "Good one.", ws="alpha")
    path = _ledger_dir(sample) / "ana.jsonl"
    with open(path, "ab") as f:
        f.write(b"{not json}\n[1, 2]\n\"str\"\n{\"summary\": \"no ref\"}\n\n")
        f.write(b'{"ref": "mail:M2", "summary": "half writ')  # no newline, cut off
    _reindex(sample)
    assert [r["ref"] for r in _rows()] == ["mail:M1"]
    ledger.record("mail:M3", "After corruption.", ws="alpha")  # append must not glue to the broken tail
    assert sorted(r["ref"] for r in _rows()) == ["mail:M1", "mail:M3"]
    cli_res = commands.status()
    assert cli_res["ok"]


def test_deleting_ledger_file_removes_rows(sample):
    ledger.record("mail:M1", "One.", ws="alpha")
    assert len(_rows()) == 1
    (_ledger_dir(sample) / "ana.jsonl").unlink()
    _reindex(sample)
    assert _rows() == []
    conn = db.connect()
    assert conn.execute("select count(*) from ledger_files").fetchone()[0] == 0
    conn.close()


def test_hand_edited_ledger_file_is_picked_up(sample):
    ledger.record("mail:M1", "One.", ws="alpha")
    path = _ledger_dir(sample) / "ana.jsonl"
    path.write_text(json.dumps({"ref": "mail:Z9", "summary": "Edited by hand, longer file"}) + "\n",
                    encoding="utf-8")
    _reindex(sample)
    assert [r["ref"] for r in _rows()] == ["mail:Z9"]


def test_team_ledger_is_one_file_per_person(sample, tmp_path, monkeypatch):
    commands.add("team-one", type="team", path=tmp_path / "shared", members=["a", "b"])
    ledger.record("mail:M1", "By ana.", ws="team-one")
    monkeypatch.setenv("ATLAS_PERSON", "ben")
    ledger.record("mail:M2", "By ben.", ws="team-one")
    ledger.record("mail:M3", "Ben again.", ws="team-one")
    d = tmp_path / "shared" / ".atlas" / "ledger"
    assert sorted(p.name for p in d.iterdir()) == ["ana.jsonl", "ben.jsonl"]
    assert len((d / "ana.jsonl").read_text(encoding="utf-8").splitlines()) == 1
    assert len((d / "ben.jsonl").read_text(encoding="utf-8").splitlines()) == 2
    assert {r["person"] for r in _rows("workspace=?", ("team:team-one",))} == {"ana", "ben"}


def test_record_never_writes_outside_target_ledger(sample, monkeypatch):
    monkeypatch.setenv("ATLAS_PERSON", "../../evil")
    res = ledger.record("mail:M1", "x", ws="alpha")
    p = _ledger_dir(sample).resolve()
    from pathlib import Path
    written = Path(res["path"]).resolve()
    assert written.parent == p
    assert sorted(x.name for x in sample.rglob("*.jsonl")) == [written.name]


def test_cli_record_json(sample, capsys):
    assert cli.main(["record", "mail:M7", "--summary", "From the CLI.", "--ws", "alpha",
                     "--modified", "2026-01-01T00:00:00Z", "--hash", "h", "--by", "bot-x", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] and out["ref"] == "mail:M7"
    [row] = _rows()
    assert row["read_by"] == "bot-x" and row["modified"] == "2026-01-01T00:00:00Z"
    assert cli.main(["record", "bad", "--summary", "x", "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "bad_ref"
