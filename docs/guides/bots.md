# Bots and connectors

Several bots can share one workspace. Atlas makes sure they share memory without reading the same email or chat twice.

## Give each bot its workspace

```bash
atlas create acme --bot grokbot
```

`--bot` records which bot the workspace is for. Point the bot's MCP config at Atlas with `ATLAS_WORKSPACE=acme` (see [Connect](../getting-started/connect.md#grok-bot-and-your-own-bots)).

A bot that uses only the MCP tools, without the Atlas skill, still gets the secret check, the team guard and version history, because those are in the code.

## Never read the same item twice

Your mail, chat, meetings, files, tickets and calendar stay the truth for events. Each workspace keeps a small ledger, `.atlas/ledger.md`, of connector items already read, one line per item:

```text
- mail:18c2f9ab 2026-12-23 grokbot
```

Any skill that reads a connector (an ingest skill, a daily brief) does this:

1. Get the item ids from the connector.
2. Ask which are new:

    ```bash
    atlas admin ledger mail:18c2f9ab mail:19d0e1 --ws acme
    ```

    It lists which are new and which were already read, and by whom.

3. Read only the new ones. Write the key points that meet the bar, each with its source (`src: mail:19d0e1`).
4. Record them:

    ```bash
    atlas admin ledger mail:18c2f9ab mail:19d0e1 --record --by grokbot --ws acme
    ```

The skill that reads the connector decides when to write. The Atlas skill decides what qualifies, where it goes and the format. Atlas never writes on its own. A daily brief is a file (for example `Daily/2026-12-23.md`), so a second bot reads it instead of building it again.

## Bots in the cloud

Atlas needs the memory folder as a real folder on the machine it runs on. A cloud bot can use your memory only if that machine mounts or syncs your drive (rclone, or the OneDrive or Google Drive client), then runs `atlas create --root <mounted folder>`. A Drive or OneDrive connector alone is not enough.

Each machine keeps its own index. Run dreaming on one machine only.

## Web chat apps

Claude.ai, ChatGPT on the web and grok.com only reach MCP servers on the internet, so they cannot reach Atlas on your computer.
