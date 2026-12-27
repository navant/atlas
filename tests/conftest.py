import pytest


@pytest.fixture(autouse=True)
def atlas_env(tmp_path, monkeypatch):
    home = tmp_path / "atlas_home"
    monkeypatch.setenv("ATLAS_HOME", str(home))
    monkeypatch.setenv("ATLAS_TODAY", "2026-12-22")
    monkeypatch.delenv("ATLAS_WORKSPACE", raising=False)
    return home


@pytest.fixture
def root(tmp_path):
    """A synced root whose name has a space and a non-ASCII character."""
    r = tmp_path / "my atlas \u00fc"
    r.mkdir()
    return r


SPEC_MEMORY = """---
title: Alpha
type: memory
tags: [alpha]
---
# Alpha memory

## Decisions
- [decision] Deliver two sessions, not four, budget cut. #budget [[Initiative one]] (src: mail:M004, 2026-12-18)
- [decision] Review meeting moved to 21 Jan, room conflict. #schedule [[Initiative one]] (src: mail:M009, 2026-12-22)

## Facts
- [fact] [[Person X]] is sponsor, Head of Operations. #people (src: meeting:K201, 2026-11-30)
- [fact] Pricing agreed for next year. #pricing [sensitive] (src: file:F310, 2026-12-05)
- [risk] Venue capacity may limit the second session. [[Initiative one]] [recheck] (src: chat:C01/17348, 2026-12-12)

## Moved
- Initiative one details: [[Initiative one#memory]]

## Relations
- owned_by [[me]]
- has_initiative [[Initiative one]]
- has_initiative [[Initiative two]]
"""

SPEC_BRIEF = """---
title: Initiative one
type: brief
tags: [training, q1]
aliases: [init-one]
---
# Initiative one

- [goal] Two hands-on sessions for 40 people.
- [status] Content 80 percent done. (2026-12-22)
- [next] Dry run with [[Person X]] on 14 Jan.

## Links
- deck file:F101, plan file:F102, tracker ticket:T-12

## Relations
- part_of [[Alpha]]
- sponsored_by [[Person X]]
- depends_on [[Initiative two]]
- uses [[session-prep]]
"""

SPEC_HISTORY = """---
title: Alpha history
type: history
---
# History

- 2026-12-10 to 2026-12-22 | memory.md | [decision] Review meeting on 14 Jan. [[Initiative one]] (src: mail:M001) | superseded_by mail:M009
- 2026-11-01 to 2026-12-18 | memory.md | [decision] Four sessions planned. [[Initiative one]] (src: meeting:K150) | superseded_by mail:M004
- 2026-12-01 to 2026-12-15 | AGENTS.md | Always answer in bullet points. | replaced by user
"""

SPEC_ME = """---
title: me
type: me
tags: [profile]
---
# Me

- [fact] Role: Manager. (src: user, 2026-12-01)
- [preference] Short answers with tables. #style (src: user, 2026-12-01)
- [fact] Ticket system access: secret:ticket-token
"""


SPEC_ALPHA_SETTINGS = {"reads_self": ["me.md"], "sensitive_words": ["pricing", "margin", "salary"]}

SPEC_SKILL = """---
name: session-prep
title: session-prep
type: skill
description: Prepare a session pack from the plan and recent feedback.
tags: [sessions]
written_by: bot-alpha
updated: 2026-12-20
---
1. Run `atlas related "<initiative>" --depth 1` to load the brief and its linked lines.
2. Open the plan file from the brief's Links section.

## Relations
- used_by [[Initiative one]]
"""


@pytest.fixture
def sample(root):
    """Self plus workspace alpha, built from spec section 11. Returns the root."""
    from atlas_cli import config

    def w(rel, text):
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    w("self/AGENTS.md", "# Rules for every bot\n\n- Never write secrets.\n")
    w("self/me.md", SPEC_ME)
    w("self/memory.md", "# Self memory\n\n- [fact] Zebra project is confidential to Self.\n")
    w("workspaces/alpha/AGENTS.md", "# Rules for this bot\n\n- Short answers.\n")
    w("workspaces/alpha/memory.md", SPEC_MEMORY)
    w("workspaces/alpha/Initiatives/initiative-one/brief.md", SPEC_BRIEF)
    w("workspaces/alpha/Archive/history.md", SPEC_HISTORY)
    w("workspaces/alpha/Skills/session-prep/SKILL.md", SPEC_SKILL)
    w("self/Skills/weekly-status/SKILL.md",
      "---\nname: weekly-status\ntitle: weekly-status\ntype: skill\ndescription: Write the weekly status.\n---\n1. Do it.\n")
    config.save_workspaces(root, [config.Workspace("alpha", "personal", root / "workspaces" / "alpha", "bot-alpha",
                                                   SPEC_ALPHA_SETTINGS)])
    config.write_config({"root": str(root)})
    return root


# 30 example pairs for matching and merging (spec section 9): (old line, new line, kind).
# kind: "safe" (Atlas may combine), "repeat" (same fact in other words, an AI decides),
# "conflict" (one replaces the other), "both" (look alike, both true).
PAIRS = [
    # safe repeats
    ("- [preference] Weekly report on Friday. [[Acme]]", "- [preference] The weekly reports on friday [[Acme]]", "safe"),
    ("- [fact] Sponsor is Bob. [[Acme]]", "- [fact] sponsor is bob [[Acme]]", "safe"),
    ("- [decision] Use SQLite for the index. [[Atlas]]", "- [decision] Use SQLite for the index [[Atlas]]", "safe"),
    ("- [preference] Short answers with tables.", "- [preference] Short answers with table.", "safe"),
    ("- [fact] The office is in Sydney. [[Acme]]", "- [fact] Office is in Sydney [[Acme]]", "safe"),
    ("- [risk] Venue capacity may limit the session. [[Initiative one]]", "- [risk] venue capacity may limit the sessions [[Initiative one]]", "safe"),
    ("- [decision] Ship plugin from main. #release [[Atlas]]", "- [decision] Ship plugin from main! #releases [[Atlas]]", "safe"),
    ("- [preference] No em dashes in docs.", "- [preference] No em dashes in the docs.", "safe"),
    # same fact, other words (an AI decides)
    ("- [preference] Weekly report on Friday. #reports [[Acme]]", "- [preference] Send Acme the report every Friday. #reports [[Acme]]", "repeat"),
    ("- [fact] Bob is the sponsor. [[Acme]]", "- [fact] Acme sponsor: Bob. [[Acme]]", "repeat"),
    ("- [decision] Index lives in atlas.db, rebuilt from files. #index [[Atlas]]", "- [decision] atlas.db is a cache rebuilt from the files. #index [[Atlas]]", "repeat"),
    ("- [preference] Keep answers short. #style", "- [preference] Answers should be short and to the point. #style", "repeat"),
    ("- [fact] Contract renews in March. #contract [[Acme]]", "- [fact] Acme renewal is due in March. #contract [[Acme]]", "repeat"),
    ("- [status] Content 80 percent done. [[Initiative one]]", "- [status] Content is mostly done, about 80 percent. [[Initiative one]]", "repeat"),
    ("- [goal] Two hands-on sessions for 40 people. [[Initiative one]]", "- [goal] Run two hands-on sessions, 40 people each. [[Initiative one]]", "repeat"),
    ("- [decision] Plugin version must match package version. #release [[Atlas]]", "- [decision] Keep plugin.json version equal to the package version. #release [[Atlas]]", "repeat"),
    # conflicts
    ("- [decision] Review meeting on 14 Jan. #schedule [[Initiative one]]", "- [decision] Review meeting on 21 Jan. #schedule [[Initiative one]]", "conflict"),
    ("- [preference] Weekly report on Friday. #reports [[Acme]]", "- [preference] Weekly report on Monday. #reports [[Acme]]", "conflict"),
    ("- [decision] Deliver four sessions. [[Initiative one]]", "- [decision] Deliver two sessions, not four. [[Initiative one]]", "conflict"),
    ("- [fact] Sponsor is Bob. [[Acme]]", "- [fact] Sponsor is Carol. [[Acme]]", "conflict"),
    ("- [preference] Use tables in answers. #style", "- [preference] Never use tables in answers. #style", "conflict"),
    ("- [fact] Budget is 40k. #budget [[Acme]]", "- [fact] Budget is 25k. #budget [[Acme]]", "conflict"),
    ("- [decision] Release after the review. #release [[Atlas]]", "- [decision] Release before the review. #release [[Atlas]]", "conflict"),
    ("- [status] Content 80 percent done. [[Initiative one]]", "- [status] Content 100 percent done. [[Initiative one]]", "conflict"),
    # both true
    ("- [preference] Short answers. #style", "- [preference] Detailed reports for Acme. #style [[Acme]]", "both"),
    ("- [fact] Bob sponsors Acme. [[Acme]]", "- [fact] Bob sponsors Initech. [[Initech]]", "both"),
    ("- [decision] Use SQLite for the index. [[Atlas]]", "- [decision] Use Postgres for the billing app. [[Billing]]", "both"),
    ("- [preference] Weekly report on Friday. [[Acme]]", "- [preference] Weekly report on Monday. [[Initech]]", "both"),
    ("- [fact] Office is in Sydney. [[Acme]]", "- [fact] Office is in Sydney. [[Initech]]", "both"),
    ("- [risk] Venue may be too small. [[Initiative one]]", "- [risk] Budget may be too small. [[Initiative two]]", "both"),
]
