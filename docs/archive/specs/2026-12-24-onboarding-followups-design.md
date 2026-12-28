# Onboarding menu and follow-ups (design)

## Why
New users reach Atlas through an AI tool and do not know what it can do. After any Atlas action they hit a dead end. Routines exist only in the README, so most users never set them up. Tools without the skill (Grok Bot) must get the same behaviour.

## Approaches
- A. Text only: menu and a "suggest one next step" rule in the skill and in the guide that MCP and `atlas fetch` send. No code; relies on the model.
- B. Hints in results: key commands return a `next` line the AI passes on. Same in every tool.
- C. Menu only, no follow-ups.
Picked: A plus B (user, 2026-12-24).

## Design
1. Menu ("what Atlas can do"), grouped: Remember and find; Workspaces and teams; AI Toolkit (skills, import memory); Upkeep (status, clean up, undo, routines). Shown once after first setup and whenever the user says "atlas", "atlas help" or "what can atlas do". Lives in the skill and, shortened, in the guide.
2. Routines at the end of setup: the AI offers index (hourly), dream (nightly) and scan (weekly), schedules only what the user picks with the OS scheduler and the full path to atlas, shows the entries first, and runs `atlas admin dream --dry-run` before scheduling dream. Atlas itself still never schedules.
3. Follow-ups: these results gain a `next` field (one sentence) and a `Next: ...` last line in `message`:
   - `create --root`: fill your profile (`atlas admin init`), then set up routines.
   - `create <workspace>`: fill it (`atlas admin init --ws <name> --from <folder>`); team workspace without a pair: `atlas admin pair`.
   - `add`: line without a [[link]]: add one so it connects; with a link: `atlas search --related <link>`.
   - `ai register`: `atlas ai migrate <name> --to <tool>` for another tool, or `atlas ai install`.
   - `admin dream`: dry run: run it without `--dry-run`; real run: `atlas admin undo <date>` reverses it.
   - `admin status`: the first problem's fix, else `atlas admin dream --dry-run`.
4. Rule in skill and guide: after every Atlas action, offer the result's `next`, or one fitting next step if there is none. One suggestion, never a list.

## Non-goals
Atlas does not schedule anything itself, and does not track whether routines exist.

## Left to the builder
Exact wording of hints and menu; keep the guide under 4000 characters.
