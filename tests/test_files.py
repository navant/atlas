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


# ---------------------------------------------------------------- memory lines (frequency, dates, merging)

from conftest import PAIRS  # noqa: E402


def P(raw):
    return files.parse_line(raw)


def test_types_are_the_eight():
    assert files.TYPES == ("decision", "fact", "preference", "risk", "status", "goal", "next", "output")


def test_parse_two_part_source_keeps_date():
    ln = P("- [preference] Short answers (src: user, claude-code, 2026-12-23)")
    assert (ln.src, ln.via, ln.date, ln.date_kind, ln.text) == ("user", "claude-code", "2026-12-23", "src", "Short answers")


def test_parse_frequency_added_important():
    ln = P("- [fact] X. #a #important [[P]] (added 2026-12-01) (frequency 3, since 2026-10-02)")
    assert (ln.date, ln.date_kind, ln.frequency, ln.since, ln.important) == ("2026-12-01", "added", 3, "2026-10-02", True)
    assert ln.text == "X. #a #important [[P]]"
    assert ln.tags == ["a", "important"]


def test_parse_learned_is_a_date():
    ln = P("- Never write secrets. (learned 2026-12-22)")
    assert (ln.date, ln.date_kind, ln.text) == ("2026-12-22", "learned", "Never write secrets.")


def test_parse_markers_in_any_order():
    ln = P("- [fact] X. (frequency 2, since 2026-10-02) (src: user, 2026-12-01)")
    assert (ln.src, ln.date, ln.frequency, ln.since, ln.text) == ("user", "2026-12-01", 2, "2026-10-02", "X.")


def test_frequency_defaults_to_one():
    ln = P(SPEC_LINE)
    assert (ln.frequency, ln.since, ln.important, ln.via, ln.date_kind) == (1, None, False, None, "src")


def test_format_parsed_fixed_order_and_roundtrip():
    raw = "- [fact] X. #a #important [[P]] (src: user, 2026-12-27) (frequency 2, since 2026-10-02)"
    assert files.format_parsed(P(raw)) == raw
    raw2 = "- [preference] Short answers (src: user, claude-code, 2026-12-23)"
    assert files.format_parsed(P(raw2)) == raw2
    raw3 = "- [fact] X. (added 2026-12-01)"
    assert files.format_parsed(P(raw3)) == raw3


def test_format_parsed_moves_markers_to_the_end_in_order():
    ln = P("- [fact] X. (frequency 2, since 2026-10-02) (src: user, 2026-12-01)")
    assert files.format_parsed(ln) == "- [fact] X. (src: user, 2026-12-01) (frequency 2, since 2026-10-02)"


def test_real_source_and_rank():
    assert files.real_source("user") and files.real_source("mail:M1")
    assert not files.real_source("claude-code") and not files.real_source("inferred") and not files.real_source(None)
    assert files.source_rank("user") == files.source_rank("ticket:T-1") == 2
    assert files.source_rank("claude-code") == files.source_rank(None) == 1
    assert files.source_rank("inferred") == 0


def test_safe_key_ignores_case_punctuation_plural_filler_and_markers():
    a = P("- [preference] Weekly report on Friday. [[Acme]]")
    b = P("- [preference] The weekly reports on friday [[Acme]] (src: user, 2026-12-01) (frequency 2, since 2026-10-01)")
    assert files.safe_key(a) == files.safe_key(b)


def test_safe_key_needs_same_type_and_links():
    a = P("- [fact] Office in Sydney. [[Acme]]")
    assert files.safe_key(a) != files.safe_key(P("- [preference] Office in Sydney. [[Acme]]"))
    assert files.safe_key(a) != files.safe_key(P("- [fact] Office in Sydney. [[Initech]]"))


@pytest.mark.parametrize("a,b", [("Review on 14 Jan", "Review on 21 Jan"), ("Send it", "Never send it"),
                                 ("Ann before Ben", "Ben before Ann"), ("Only on Friday", "On Friday")])
def test_safe_key_never_joins_different_meaning(a, b):
    assert files.safe_key(P(f"- [fact] {a}")) != files.safe_key(P(f"- [fact] {b}"))


def test_safe_key_strict_compares_text_exactly():
    a = P("- [fact] Sponsor is Bob. (src: user, 2026-12-01)")
    assert files.safe_key(a, strict=True) == files.safe_key(P("- [fact] Sponsor is Bob. (src: mail:M2, 2026-12-09)"), strict=True)
    assert files.safe_key(a, strict=True) != files.safe_key(P("- [fact] sponsor is Bob"), strict=True)


def test_pairs_safe_repeats_match_and_others_never_do():
    for old, new, kind in PAIRS:
        same = files.safe_key(P(old)) == files.safe_key(P(new))
        assert same == (kind == "safe"), (old, new, kind)


def test_similarity_finds_80_percent_of_conflict_and_repeat_pairs():
    wanted = [(o, n) for o, n, k in PAIRS if k in ("conflict", "repeat")]
    found = [p for p in wanted if files.similarity(P(p[0]), P(p[1])) >= 0.5]
    assert len(found) >= 0.8 * len(wanted), [p for p in wanted if p not in found]


def test_similarity_ignores_important_tag():
    a = P("- [fact] Apples are red. #important")
    b = P("- [fact] Boats float well. #important")
    assert files.similarity(a, b) < 0.5


def test_merge_counts_only_later_real_source():
    m = files.merge_lines(P("- [fact] X. (src: user, 2026-10-02)"), P("- [fact] x (src: user, 2026-11-14)"))
    assert (m.frequency, m.since, m.date, m.text, m.src) == (2, "2026-10-02", "2026-11-14", "x", "user")
    assert files.format_parsed(m) == "- [fact] x (src: user, 2026-11-14) (frequency 2, since 2026-10-02)"


@pytest.mark.parametrize("new", ["- [fact] x (src: user, 2026-10-02)",          # same day
                                 "- [fact] x (src: inferred, 2026-11-14)",      # AI guess
                                 "- [fact] x (src: claude-code, 2026-11-14)",   # tool name, no speaker
                                 "- [fact] x (added 2026-11-14)"])              # Atlas's save date
def test_merge_does_not_count_weak_or_same_day_repeat(new):
    m = files.merge_lines(P("- [fact] X. (src: user, 2026-10-02)"), P(new))
    assert m.frequency == 1


def test_merge_better_source_keeps_its_wording():
    m = files.merge_lines(P("- [fact] Exact words. (src: user, 2026-10-02)"), P("- [fact] exact words (src: inferred, 2026-12-01)"))
    assert (m.text, m.src, m.date) == ("Exact words.", "user", "2026-10-02")


def test_merge_same_connector_item_does_not_count():
    m = files.merge_lines(P("- [fact] X. (src: mail:M1, 2026-10-02)"), P("- [fact] X. (src: mail:M1, 2026-10-05)"))
    assert m.frequency == 1


def test_merge_takes_higher_count_never_sum():
    old = P("- [fact] X. (src: user, 2026-11-01) (frequency 3, since 2026-09-01)")
    assert files.merge_lines(old, P("- [fact] X. (src: user, 2026-11-01) (frequency 4, since 2026-08-01)")).frequency == 4
    m = files.merge_lines(old, P("- [fact] X. (src: user, 2026-12-01) (frequency 4, since 2026-08-01)"))
    assert (m.frequency, m.since) == (5, "2026-08-01")


def test_merge_old_without_real_date_starts_at_one():
    for old in ("- [fact] X.", "- [fact] X. (added 2026-10-01)"):
        assert files.merge_lines(P(old), P("- [fact] X. (src: user, 2026-12-01)")).frequency == 1


def test_merge_keeps_important_from_either():
    m = files.merge_lines(P("- [fact] X. #important [[P]] (src: user, 2026-10-02)"), P("- [fact] x [[P]] (src: user, 2026-11-14)"))
    assert m.important and "#important" in files.format_parsed(m)
    assert files.format_parsed(m).index("#important") < files.format_parsed(m).index("[[P]]")


def test_strength_levels():
    assert files.strength(P("- [fact] X. (src: user, 2026-12-01)")) == "new"
    assert files.strength(P("- [fact] X. (src: user, 2026-12-01) (frequency 2, since 2026-11-01)")) == "repeated"
    assert files.strength(P("- [fact] X. (src: user, 2026-12-01) (frequency 3, since 2026-11-21)")) == "repeated"
    assert files.strength(P("- [fact] X. (src: user, 2026-12-01) (frequency 3, since 2026-11-01)")) == "strong"


@pytest.mark.parametrize("a,b", [
    ("- [fact] Offset is -5.", "- [fact] Offset is 5."),
    ("- [fact] Latency <100ms.", "- [fact] Latency >100ms."),
    ("- [fact] Budget $40k.", "- [fact] Budget €40k."),
    ("- [fact] Fee is 5%.", "- [fact] Fee is 5."),
    ("- [decision] Pick option [A].", "- [decision] Pick option [B]."),
    ("- [fact] Show the news.", "- [fact] Show the new."),
])
def test_safe_key_symbols_and_short_plurals_never_join(a, b):
    assert files.safe_key(P(a)) != files.safe_key(P(b))


def test_merge_keeps_tags_from_both_lines():
    old = P("- [decision] Use pytest. #repo-a (src: user, 2026-11-01)")
    new = P("- [decision] use pytest #repo-b (src: user, 2026-12-01)")
    m = files.merge_lines(old, new)
    assert "#repo-a" in m.raw and "#repo-b" in m.raw
