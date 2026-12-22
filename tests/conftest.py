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


SPEC_ALPHA_JSON = """{
  "name": "alpha",
  "type": "personal",
  "bot": "bot-alpha",
  "reads_self": ["me.md"],
  "limits": { "memory_lines": 150, "brief_lines": 30 },
  "stale_days": { "status": 7, "roles": 90 },
  "sensitive_words": ["pricing", "margin", "salary"]
}
"""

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

    w("self/AGENTS.md", "# Rules for every bot\n\n- Never write secrets. Use `atlas secret set`.\n")
    w("self/me.md", SPEC_ME)
    w("self/memory.md", "# Self memory\n\n- [fact] Zebra project is confidential to Self.\n")
    w("workspaces/alpha/AGENTS.md", "# Rules for this bot\n\n- Short answers.\n")
    w("workspaces/alpha/memory.md", SPEC_MEMORY)
    w("workspaces/alpha/Initiatives/initiative-one/brief.md", SPEC_BRIEF)
    w("workspaces/alpha/Archive/history.md", SPEC_HISTORY)
    w("workspaces/alpha/workspace.json", SPEC_ALPHA_JSON)
    w("workspaces/alpha/Skills/session-prep/SKILL.md", SPEC_SKILL)
    w("self/Skills/weekly-status/SKILL.md",
      "---\nname: weekly-status\ntitle: weekly-status\ntype: skill\ndescription: Write the weekly status.\n---\n1. Do it.\n")
    config.save_workspaces(root, [config.Workspace("alpha", "personal", root / "workspaces" / "alpha", "bot-alpha")])
    config.write_config({"root": str(root)})
    return root


@pytest.fixture
def memory_secrets(monkeypatch):
    """Use the in-process secret backend and start with it empty."""
    from atlas_cli import secrets

    monkeypatch.setenv("ATLAS_SECRET_BACKEND", "memory")
    secrets._MEMORY.clear()
    yield secrets._MEMORY
    secrets._MEMORY.clear()
