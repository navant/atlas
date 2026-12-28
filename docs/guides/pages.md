# People, events and topics

Pages collect everything about one person, one event or one topic. They are optional: a `[[link]]` works without a page.

## Make a page

| Ask your AI | Or type | You get |
|---|---|---|
| "make a page for Ana Lee" | `atlas create "Ana Lee.md" --template person` | `People/Ana Lee.md` |
| "write up the Acme offsite" | `atlas create acme-offsite.md --template event` | `Events/2026-12-20-acme-offsite.md` |
| "make a topic page for pricing" | `atlas create Pricing.md --template topic` | `Topics/Pricing.md` |

- A bare name goes to the folder for that kind: `People/`, `Events/` or `Topics/`. Change these under `places` in `atlas.json`. A workspace can set its own, and a team sets them in its `workspace.json`. A name with a folder in it is used as given.
- Event file names start with the event date, so they sort and stay unique. Atlas adds today's date if you leave it out.
- Event pages are for things that already happened: what happened, decisions, follow-ups, people. Your calendar stays the truth for what is planned.
- A topic page holds a summary, key facts and open questions.
- Put other spellings of a name in the page's `aliases` (for example `aliases: [Ana, A. Lee]`), so links in any spelling find it.

## How pages fill up

Once a page exists, when you ask your AI to remember something that names Ana or the offsite, it first shows the line with the suggested links and tags:

```text
- [next] Send Ana the pricing deck by Friday. [[Ana Lee]] [[Acme offsite]] #pricing (src: user, 2026-12-21)
Suggested: [[Ana Lee]], [[Acme offsite]], #pricing. Add these?
```

It saves after you say yes, so the page's backlinks collect everything about her. A follow-up from an event goes on the person's page too, linked to the event. With nothing to suggest, your AI saves at once.

In the terminal, `create`, `add` and `update` return `link_hints` for names that have a page but no link, and `add --preview` shows them without writing.

## Keeping pages fresh

`atlas fetch` shows how many pages of each kind there are. Dreaming's review list suggests:

- **missing pages:** a name linked 5 times with no page,
- **orphans:** pages nothing links to (never deleted, only listed),
- **stale pages:** pages not edited for 90 days while new lines mention them.

Say **"atlas tidy up"** and your AI asks before making missing pages, and refreshes stale ones from their backlinks. See [Upkeep and dreaming](upkeep.md).

## Templates

Each kind starts from a template in `templates/` in your memory folder: `memory.md`, `project.md`, `area.md`, `person.md`, `event.md`, `topic.md`. Edit them to change what a new page contains. `{{title}}` becomes the page title and `{{name}}` the space's name.
