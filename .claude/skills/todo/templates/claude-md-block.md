## How changes are made here

This project uses the `todo` skill. Its steps are the rules; the short version:

- **Nothing is changed on the spot.** New requests, bugs, ideas and questions go in the Inbox in `docs/todo.md`. Triage turns them into numbered items.
  - Exception: the user says "now".
  - Exception: it's a bug in work this session is still building.
- **"do N" or "do <group>" builds from `docs/todo.md`:** plan, build, check, update the docs, add a changelog entry, remove the item, then one commit that names the number.
- **`docs/todo.md` holds only open work.** `docs/changelog.md` records what was finished and why. Item numbers never change and are never reused.
