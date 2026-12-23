import re

import pytest

from atlas_cli import files
from atlas_cli.config import AtlasError

SPEC_LINE = "- [decision] Deliver two sessions, not four. #budget [[Initiative one]] (src: mail:M004, 2026-12-18)"


def test_parse_line_spec_example():
    ln = files.parse_line(SPEC_LINE)
    assert ln.category == "decision"
    assert ln.tags == ["budget"]
    assert ln.links == ["Initiative one"]
    assert ln.src == "mail:M004"
    assert ln.date == "2026-12-18"
    assert ln.text.startswith("Deliver two sessions")
    assert ln.sensitive is False
    assert ln.raw == SPEC_LINE


def test_parse_line_link_heading_and_no_tag_from_heading():
    ln = files.parse_line("- [fact] See [[Initiative one#memory]] now.")
    assert ln.links == ["Initiative one"]
    assert ln.tags == []


def test_parse_line_no_category():
    ln = files.parse_line("- Never write secrets. (learned 2026-12-22)")
    assert ln.category is None
    assert ln.text.startswith("Never write secrets")


def test_parse_line_sensitive():
    ln = files.parse_line("- [fact] Pricing agreed for next year. #pricing [sensitive] (src: file:F310, 2026-12-05)")
    assert ln.sensitive is True
    assert ln.category == "fact"


def test_parse_non_bullet_returns_none():
    assert files.parse_line("# Heading") is None
    assert files.parse_line("plain text") is None


def test_front_matter_roundtrip():
    text = "---\ntitle: Initiative one\ntype: brief\ntags: [training, q1]\naliases: [init-one]\nsensitive: true\n---\n# Body\n"
    meta, body = files.split_front_matter(text)
    assert meta == {"title": "Initiative one", "type": "brief", "tags": ["training", "q1"],
                    "aliases": ["init-one"], "sensitive": True}
    assert body == "# Body\n"
    assert files.split_front_matter(files.join_front_matter(meta, body)) == (meta, body)


def test_front_matter_block_lists_like_obsidian_clippings():
    text = ('---\ntitle: "How to price"\nsource: "https://example.com/x"\nauthor:\n  - "[[Jane Doe]]"\n'
            'tags:\n  - clippings\n  - "pricing"\naliases:\n---\nBody\n')
    meta, body = files.split_front_matter(text)
    assert meta["tags"] == ["clippings", "pricing"]
    assert meta["author"] == ["[[Jane Doe]]"]
    assert meta["source"] == "https://example.com/x"
    assert meta["aliases"] == ""
    assert body == "Body\n"


def test_no_front_matter():
    assert files.split_front_matter("# Just body\n") == ({}, "# Just body\n")


def test_crlf_parses_and_write_keeps_crlf(tmp_path):
    p = tmp_path / "memory.md"
    p.write_bytes(b"---\r\ntitle: A\r\n---\r\n# A\r\n\r\n- [fact] one\r\n")
    assert [ln.category for _, ln in files.bullet_lines(p)] == ["fact"]
    assert files.append_line(p, "- [fact] two") is True
    data = p.read_bytes()
    assert re.search(rb"(?<!\r)\n", data) is None
    assert data.endswith(b"- [fact] two\r\n")


def test_bom_reads(tmp_path):
    p = tmp_path / "me.md"
    p.write_bytes(b"\xef\xbb\xbf- [fact] x\n")
    assert [n for n, _ in files.bullet_lines(p)] == [1]


def test_bullet_lines_numbers_count_front_matter(tmp_path):
    p = tmp_path / "m.md"
    p.write_text("---\ntitle: T\n---\n# T\n- [fact] a\n- [fact] b\n", encoding="utf-8")
    assert [n for n, _ in files.bullet_lines(p)] == [5, 6]


def test_append_line_idempotent(tmp_path):
    p = tmp_path / "m.md"
    p.write_text("# T\n", encoding="utf-8")
    assert files.append_line(p, "- [fact] a") is True
    before = p.read_bytes()
    assert files.append_line(p, "- [fact] a") is False
    assert p.read_bytes() == before


def test_append_line_creates_section(tmp_path):
    p = tmp_path / "m.md"
    p.write_text("# T\n\n## Facts\n- [fact] a\n\n## Relations\n- part_of [[X]]\n", encoding="utf-8")
    files.append_line(p, "- [fact] b", section="Facts")
    files.append_line(p, "- [risk] c", section="Risks")
    lines = p.read_text(encoding="utf-8").splitlines()
    assert lines.index("- [fact] b") == lines.index("- [fact] a") + 1
    assert lines[-2:] == ["## Risks", "- [risk] c"]


def test_append_line_creates_missing_file(tmp_path):
    p = tmp_path / "new.md"
    assert files.append_line(p, "- [fact] a") is True
    assert p.read_text(encoding="utf-8") == "- [fact] a\n"


def test_replace_line_and_remove(tmp_path):
    p = tmp_path / "m.md"
    p.write_text("- [fact] a\n- [fact] b\n", encoding="utf-8")
    files.replace_line(p, "- [fact] a", "- [fact] A")
    assert p.read_text(encoding="utf-8") == "- [fact] A\n- [fact] b\n"
    files.replace_line(p, "- [fact] b", None)
    assert p.read_text(encoding="utf-8") == "- [fact] A\n"


def test_replace_line_missing_raises(tmp_path):
    p = tmp_path / "m.md"
    p.write_text("- [fact] a\n", encoding="utf-8")
    with pytest.raises(AtlasError) as e:
        files.replace_line(p, "- [fact] zzz", None)
    assert e.value.code == "line_not_found"


def test_read_text_missing_raises(tmp_path):
    with pytest.raises(AtlasError) as e:
        files.read_text(tmp_path / "nope.md")
    assert e.value.code == "file_missing"


def test_unicode_roundtrip(tmp_path):
    p = tmp_path / "m.md"
    files.append_line(p, "- [fact] caf\u00e9 \u4e2d\u6587 \U0001f600")
    assert files.bullet_lines(p)[0][1].text == "caf\u00e9 \u4e2d\u6587 \U0001f600"


def test_today_uses_env_then_real_date(monkeypatch):
    assert files.today() == "2026-12-22"
    monkeypatch.delenv("ATLAS_TODAY")
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", files.today())


def test_history_append_range_and_single_date(tmp_path):
    h = tmp_path / "alpha" / "Archive" / "history.md"
    files.history_append(h, started="2026-12-10", ended="2026-12-22", file="memory.md",
                         text="[decision] Review on 14 Jan.", reason="superseded_by mail:M009")
    files.history_append(h, started=None, ended="2026-12-21", file="dream clean",
                         text="duplicate removed", reason="")
    rows = files.history_read(h)
    assert rows[0] == {"started": "2026-12-10", "ended": "2026-12-22", "file": "memory.md",
                       "text": "[decision] Review on 14 Jan.", "reason": "superseded_by mail:M009"}
    assert rows[1]["started"] is None and rows[1]["ended"] == "2026-12-21"
    assert "- 2026-12-10 to 2026-12-22 | memory.md | [decision] Review on 14 Jan. | superseded_by mail:M009" in h.read_text(encoding="utf-8")


def test_history_creates_front_matter(tmp_path):
    h = tmp_path / "alpha" / "Archive" / "history.md"
    files.history_append(h, started=None, ended="2026-12-22", file="memory.md", text="x", reason="r")
    meta, _ = files.split_front_matter(h.read_text(encoding="utf-8"))
    assert meta["type"] == "history"
    assert meta["title"] == "alpha history"


def test_history_read_spec_sample(tmp_path):
    h = tmp_path / "history.md"
    h.write_text(
        "---\ntitle: Alpha history\ntype: history\n---\n# History\n\n"
        "- 2026-12-10 to 2026-12-22 | memory.md | [decision] Review meeting on 14 Jan. [[Initiative one]] (src: mail:M001) | superseded_by mail:M009\n"
        "- 2026-12-01 to 2026-12-15 | AGENTS.md | Always answer in bullet points. | replaced by user\n"
        "- 2026-12-21 | dream clean | duplicate removed: [fact] [[Person X]] is sponsor.\n",
        encoding="utf-8",
    )
    rows = files.history_read(h)
    assert len(rows) == 3
    assert rows[0]["reason"] == "superseded_by mail:M009"
    assert rows[1]["file"] == "AGENTS.md"
    assert rows[2]["started"] is None and rows[2]["reason"] == ""
