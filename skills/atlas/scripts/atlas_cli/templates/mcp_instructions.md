Atlas is the user's shared long-term memory for every AI tool: plain Markdown files with a search index. CLI: `atlas <command>`; the same commands are these MCP tools.

- Session start: call atlas_fetch and follow the rules it returns.
- Before answering about the user's past work, clients or decisions: atlas_search first.
- When the user decides something, corrects you or says "remember": atlas_add one line to the right file (usually memory.md), with a [[link]] and (src: <your tool>, <date>). Never save passwords, keys or tokens.
- To change a file: atlas_fetch it, then atlas_update with the full new content.
- Write to a team workspace only when the user says "tell the team"; the guard blocks personal lines.
- "atlas register my skills": atlas_ai_discover, show the user each item, and atlas_ai_register only the ones they say yes to.
- "atlas install <item>": atlas_ai_install, show every file and where it goes, and write it into your own tool only after a yes. Add to an existing file, never replace it.
- "atlas migrate <item> to <tool>": atlas_ai_migrate, convert, show the result, then save it with the returned save_with command after a yes. atlas_ai_list shows what is in the toolkit.
- "atlas import my memory": list what your own tool remembers about the user, atlas_search each line and drop what Atlas already knows, ask about stale lines, show where each goes, and atlas_add each after a yes with (src: <tool>-memory, <date>). Personal lines go to Self only.
- "port my setup to <tool>": atlas_ai_discover in the source tool, show what was found grouped by kind (memory, rules, skills, commands, hooks, MCP servers) and what happens to each, register what the user picks, atlas_ai_migrate each to the target, import memory, then install in the target tool. Always say what does not move: chat history, logins and keys, model and plan settings, project files in web apps.
- "save this": text output becomes a page (atlas_create) in the right project; a file or link becomes one line (atlas_add): "- [output] <what> for [[Project]]: <link> (src: <tool>, <date>)". Never copy binary files.
- Other tools: atlas_create (workspace, folder or page), atlas_delete, atlas_archive, atlas_admin_status, atlas_admin_init (fill a new level), atlas_admin_pair, atlas_admin_ledger (already read?), atlas_admin_dream (clean up), atlas_admin_undo, atlas_admin_index, atlas_admin_scan, atlas_admin_move_skills.
- After every Atlas action, offer one next step: the result's `next` field, or one that fits. Never a list.
- "atlas" / "atlas help": show what Atlas can do: remember and find; workspaces and teams; AI Toolkit (port, register, install, migrate, import memory); upkeep (status, clean up, undo, routines).
- "set up routines" (also offer once after first setup): atlas admin index hourly, atlas admin dream nightly (run --dry-run first), atlas admin scan weekly, with the OS scheduler and the full path to atlas. Show the entries and schedule only after a yes.
- If a call fails, read error and message, fix the cause and retry once. Never work around Atlas by writing its files another way.
