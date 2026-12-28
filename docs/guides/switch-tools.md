# Switch AI tools (AI Toolkit)

Every AI tool keeps its own setup: Claude Code has skills, slash commands, hooks and MCP servers, Codex has `AGENTS.md` and skills, Cursor has rules. The AI Toolkit is one place for all of them, so something you build in one tool can be used in another.

## Move to another tool

1. **In the tool you use now**, say **"atlas port my setup to <new tool>"**. Your AI lists everything it found, grouped by kind, and says what moves as is, what gets converted, and what cannot move. You pick. It saves your choices to the toolkit and converts them for the new tool. Say **"atlas import my memory"** to bring along what this tool remembers about you.
2. **In the new tool**, say **"atlas install <item>"** for each item. Your AI shows each file and where it goes, and writes it only after you say yes. Your memory needs no step: the new tool reads it at the start of every session.

| Moves | Notes |
|---|---|
| Memory: facts, preferences, decisions | Through "atlas import my memory". Duplicates are skipped |
| Rules and custom instructions | `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, Cursor rules, converted to the new tool's format |
| Skills, slash commands, saved prompts, evals | Converted to the new tool's format |
| MCP servers | Copied without keys and tokens. You fill those in again |
| Hooks | Only where the new tool has hooks. Otherwise they become a written rule |

!!! note "What does not move"
    Chat history, logins and keys, model and plan settings, and project files inside web apps (ChatGPT, Claude.ai, the Grok app). For a web app, your AI gives you the converted text to paste.

## Share skills between tools you use together

Say **"atlas register my skills"**. Your AI finds the skills, rules, slash commands, hooks and MCP servers in your tools and saves the ones you pick. Later, in any tool, "atlas install pdf-report" writes it there after you say yes.

## The toolkit folder

```text
self/AI-Toolkit/
├── skills/pdf-report/
│   ├── toolkit.json      what it is, which tool it came from, which versions exist
│   ├── claude-code/      the version you registered
│   └── codex/            added later by migrate
└── rules/  commands/  hooks/  mcp/  evals/  other/
```

Self's toolkit is visible to every workspace and team. A workspace can have its own `AI-Toolkit/` too.

## The five commands

Each is also an MCP tool your AI calls for you.

| Command | What it does |
|---|---|
| `atlas ai discover` | Lists what each AI tool on this computer has, with an id and a status: `new`, `registered` or `changed`. Add `--from <project>` to look in a project folder too |
| `atlas ai register <id or path> --kind skills` | Copies one item in. Markdown gets the full secret check, scripts and data files the known key formats. Binary files are refused |
| `atlas ai list` | What is in the toolkit |
| `atlas ai migrate <name> --to codex` | Hands your AI the item and both tools' conventions so it can convert it. `--from <tool>` picks the version to convert from. With no name: every item that has no Codex version yet |
| `atlas ai install <name> --tool codex` | Hands your AI that tool's version and where it goes. A hook shows the exact command first |

Kinds: `skills`, `rules`, `commands`, `hooks`, `mcp`, `evals`, `other`. Full flags: [CLI reference](../reference/cli.md).

## Safety

- Your AI asks before each register and each install. Atlas itself only reads and writes inside your memory folder.
- MCP servers are copied without secrets: every env and header value, and any secret in the args or URL, becomes `<set in target>`.
- Logins, keys and chat history never port.

## Upgrading from `Skills/` folders

Versions before the AI Toolkit kept skills in `Skills/` folders. `atlas admin status` tells you if any are left.

```bash
atlas admin move-skills            # show the plan, change nothing
atlas admin move-skills --apply    # move them into AI-Toolkit/skills/<name>/generic/
atlas admin move-skills --undo     # move them back
```
