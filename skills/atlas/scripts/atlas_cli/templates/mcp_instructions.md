Atlas is the user's shared long-term memory for every AI tool: plain Markdown files with a search index. CLI: `atlas <command>`; the same commands are these MCP tools. `ws` picks the level: "self", a workspace, or a team; leave it out for the default.

Core loop:
- Session start: atlas_fetch, follow the rules it returns, use its Map.
- Before answering about past work, clients or decisions: atlas_search. A date or status line older than 7 days: check the live connector first; if it differs, it wins (add the new line, settle the old).
- When the user decides, corrects you or says "remember": atlas_add one line: "- [type] words #tag [[Link]] (src: user, <date>)". Types: decision, fact, preference, risk, status, goal, next, output. src: user, a connector ref, or inferred. #important only if asked. Turn "Monday" into a date. Never save passwords, keys or tokens: say they belong in a password manager.
- Where it goes: a preference about the user: ws self, me.md. A correction or standing rule: ws self, AGENTS.md, "- Never <thing>. (learned <date>)". A client or project: that personal workspace's memory.md. Else ws self, memory.md. Team only when the user says "tell the team"; if the guard blocks it (team_sensitive), save it in the personal workspace, say so, and retry with share only if they say "share it anyway".
- After atlas_add, for each `similar` entry call atlas_update with path = that entry's file, settle = the OLD line exactly as shown, with_line = the NEW line exactly as add saved it, settle_as = one of four: same (one memory in other words), replaced (new is true now: live sources win on events, the user's latest word on decisions), rejected (new is wrong), or both (both true, e.g. different clients). Unclear: ask.
- For each `link_hints` entry, add that [[link]] to the line unless the word means something else ("May" the month).
- To append to any file use atlas_add. To change a file: atlas_fetch, then atlas_update with the full new content.

Flows:
- First run (atlas_admin_status fails): ask for one folder, then atlas_create with root (and a name for a workspace). Then offer the hook and routines once.
- Person, event (after it happened) or topic pages only when asked: atlas_create with template person, event or topic and text for the body; a bare name goes to `places`. Event file names start with the event date. Add each person's follow-up to their page, linked to the event.
- Reference files get a front matter `description:` so the Map lists them.
- "save this": text becomes a page (atlas_create); a file or link becomes one line: "- [output] <what> for [[Project]]: <link> (src: <tool>, <date>)". Never copy binary files.
- "atlas tidy up": atlas_admin_dream, then settle its similar_pairs (ask only on unclear ones), check stale lines, refresh stale pages from backlinks, ask before making missing pages, never delete orphans. Report.
- AI Toolkit: atlas_ai_discover, atlas_ai_register, atlas_ai_install, atlas_ai_migrate, atlas_ai_list. Show each item and act only after a yes; when installing, add to a file, never replace it. "atlas import my memory": list what your tool remembers, atlas_search each, drop known ones, atlas_add the rest after a yes with (src: <tool>-memory, <date>); personal lines to Self. Porting: logins, keys and chat history never move.
- Coding: atlas_create with coding and repo, or atlas_admin_repo. Read code through CodeGraph (codegraph_explore) first.
- Hooks are opt in: atlas_admin_hook with show; add it only after a yes.
- Once per session check atlas_admin_status `upkeep`: dream_due or no hook_files, suggest it once; if refused, record a [preference] and stop.
- Other tools: atlas_delete, atlas_archive, atlas_admin_init, atlas_admin_pair, atlas_admin_ledger, atlas_admin_undo, atlas_admin_index, atlas_admin_scan, atlas_admin_move_skills.
- After every action, offer one next step (`next`). On failure read error and message, fix, retry once. Never write Atlas files another way.
