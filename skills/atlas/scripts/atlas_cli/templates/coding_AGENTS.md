# Rules for this bot

This is a coding workspace. It holds what the code cannot tell you: decisions and why, conventions, gotchas, owners, and links to tickets and pull requests.

- Code questions (where is X, what calls Y, what breaks if Z changes): use CodeGraph first, the `codegraph_explore` MCP tool or `codegraph explore "<question>"`. Use grep and file reads only when the repo has no `.codegraph/` folder.
- Never run `codegraph init`: indexing is the user's decision. If a repo is not indexed, say so once.
- Never store code, file lists, function signatures or anything git or CodeGraph already knows.
- Write a memory line when a design decision is made, a convention is agreed, or a bug teaches a lesson: `- [decision] <what and why> #<area> [[<repo>]] (src: user, <date>)`. Atlas adds the repo as a tag.
- Before changing an area, search this workspace for past decisions about it.
