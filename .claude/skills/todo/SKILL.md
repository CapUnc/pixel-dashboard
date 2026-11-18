---
name: todo
description: The user's change workflow for every project. Use when they give a change request, bug, idea or question to log (rapid-fire feedback while testing, "add to the to-do", "inbox"), or ask what the to-do commands are (help), triage the inbox, show the to-do list, "do N" or "do <group>", tidy the list, audit the docs, or set a project up with docs/todo.md and docs/changelog.md.
argument-hint: "[request | help | triage | list | do N | tidy | audit | setup]"
---

# The to-do workflow

The user tests what's built and fires off bugs, changes, ideas and questions one after another. Nothing is built on the spot. Each request is captured in an Inbox. Triage turns the Inbox into a to-do list that a fresh agent, with no memory of the chat, can build from. The user then says "do N" to build an item.

Each project has two files:
- `docs/todo.md`: open work only (template: `templates/todo.md`).
- `docs/changelog.md`: what was finished, newest first, and why (template: `templates/changelog.md`).

The project's `CLAUDE.md` is the map of how the code works. Where its rules differ from this skill (a sign-off step for art, a review page, a test command), the project's rules win.

## Pick the mode

| The user says | Mode |
| --- | --- |
| `help`, "what can I type?" | Help |
| `triage`, "sort the inbox" | Triage |
| `list`, "show the to-do list" | List |
| `do 41`, `do 41 to 44`, `do <group name>` | Build |
| `tidy`, "regroup the list" | Tidy |
| `audit`, "check the docs" | Audit |
| `setup`, or the project has no `docs/todo.md` yet | Setup |
| "done with 41", "41 looks good" | Clear (see Waiting on you and Questions answered) |
| anything else: a change, a bug, an idea, a question | Capture |

If `docs/todo.md` is missing and the mode isn't Setup or Help, run Setup first.

## Help

Reply with the block below exactly as written, then stop. Don't read or change any files. If `docs/todo.md` exists, add one line at the end: the next number, and how many lines are in the Inbox.

```
/todo commands

Log things (nothing gets built)
  /todo <anything>         A change, bug, idea or question goes in the Inbox.
                           Say "now" in it to have it built straight away.
                           Say "future idea" to put it in Long-term ideas.

Sort and look
  /todo triage             Turn the Inbox into numbered items, answer the questions.
  /todo list               Show what's open: waiting on you, questions, the build list.
  /todo tidy               Regroup and reorder the build list.

Build
  /todo do 41              Build item 41: plan, build, check, docs, changelog, commit.
  /todo do 41 to 44        Build several in a row.
  /todo do Quick fixes     Build a whole group by its name.

Clear
  /todo 41 looks good      Clear a "Waiting on you" line.
  /todo done with 57       Clear an answered question (decisions go to the changelog).

Upkeep
  /todo audit              Check the docs against the code and fix what's stale.
  /todo setup              Set up a new project, or convert an old to-do list.
  /todo help               This list.

Ratings on each item: Effort 1-5, Risk low/medium/high, and the model to use.
```

## Rules for editing docs/todo.md (every mode)

- **Re-read the file right before each edit.** Another chat may have changed it since you last looked.
- **Make small, exact edits. Never rewrite the whole file.** That way two chats can't wipe out each other's work.
- **Numbers.** Take the number in the `Next number:` line, and raise that line by one in the same edit. Items and questions share one counter. A number is never reused or changed, even after its item is moved, finished or deleted. That's why "do N" always means the same thing.
- **Plain words, short sentences.** The user reads this file. Say what a thing does, not what it's called in the code, and add the code name in backticks after it.

## Capture

1. Write each request as one line under `## Inbox`: `- (YYYY-MM-DD) ...`.
2. **Make it stand alone.** The agent that triages it won't have this chat. Replace "this", "that button" and "it" with the real thing: the screen, slide, page, file or setting. For a bug, say what the user did, what happened, and what they expected. Quote their words when the wording matters.
3. One message with three requests gives three lines. Split a request that mixes unrelated things.
4. Tag a question `[question]` and a someday idea `[idea]`. An idea the user plainly calls long-term ("one day", "not now") goes straight under `## Long-term ideas` instead.
5. Don't research, rate or number anything yet. A quick look to name the thing correctly is fine.
6. Reply with one short line per request ("Inbox: the clock's colon blinks out of step") and stop. Don't build.
7. You don't need a commit for each capture. The lines go in with the next commit, which triage makes.

**Exceptions: build straight away when**
- the user says "now" ("fix this now", "do it now"). Give it a number and follow Build, changelog entry included.
- it's a bug in the work this same session is building and hasn't finished. Fix it as part of that work.

## Triage

Work through the Inbox, oldest first. For each line:

- **Same as an open item:** add the new detail to that item and delete the line.
- **Clashes with an open item, or with a decision in `docs/changelog.md`:** handle it as normal, but list the clash for the user with both sides. Don't pick a side.
- **`[question]`:** research it (the code, the API's docs or live data, `docs/changelog.md`, `git log`). Answer it as a numbered entry under `## Questions answered`: the question, the answer, and where the answer came from (files, links). If the answer is no, say what would make it possible.
- **`[idea]`:** move it to `## Long-term ideas`.
- **Anything else becomes an item:**
  - **Light research only.** Read enough code to know where the change goes. Check it's possible: if it needs data, confirm the API really has that data. Spot what it depends on. Don't write a step-by-step plan; Build does that, because plans go stale while other items land.
  - **If it isn't possible,** answer it as a question instead: why not, and what the alternatives are.
  - Write it with the item template, rate it, and put it in a group (see below).
- Delete each Inbox line once it's handled.

Then report: each new number with one line and its ratings; any clashes; any open questions the user has to answer; any regrouping. Commit (e.g. "To-do: triage, items 54 to 58").

## The item template

```
#### 54. Short title
- **Effort** 2/5 · **Risk** low · **Model** Sonnet
- **Ask:** what the user wants, specific enough to build without the chat.
- **Where:** the files, functions, settings and screens involved.
- **Done when:** how to check it works: a test, a command, or what to look at.
- **Depends on:** item numbers, or "nothing".
- **Open questions:** what the user has to decide first (leave the line out if none). While this line is there, Build asks before building the item. Delete it once the user answers, and write the answer into the item.
- **Notes:** research findings worth keeping (optional).
```

While an item is being built, add a line: `- **In progress** since YYYY-MM-DD`.

## Ratings

**Effort** (how much work):
- 1: a setting, wording, or one line.
- 2: a small change in one file.
- 3: several files, but the way is clear.
- 4: a new feature, or the way isn't clear yet.
- 5: a new system, or lots of research and trial.

**Risk** (how bad it is if it goes wrong):
- **low:** you'd see it at once and it's easy to undo (looks, wording, layout).
- **medium:** it breaks a feature, but you'd notice.
- **high:** it can lose data, touches secrets, money or other people, is hard to undo, or **fails silently** (wrong data shown as if right, a job that quietly stops).

**Model:**
- Opus: risk high, or effort 4 or 5.
- Sonnet: effort 3, or effort 1 to 2 at medium risk.
- Sonnet or Haiku: effort 1 to 2 at low risk.

When torn between two ratings, pick the higher one.

## Grouping and order

- **A group** is items best built together in one session: the same feature, the same part of the code, a chain of dependencies, a batch of quick hitters (effort 1 to 2), UI polish, one back-end piece. These are examples; any grouping that makes sense works.
- **Name groups by what they are** ("Console fixes"), never by number. The user can say "do Console fixes".
- **One line under each group heading:** why these go together, and the group's model (the highest any of its items needs).
- **Keep groups small** enough for one build session (about 1 to 6 items). Split a group that grows past that.
- **Order is top to bottom:**
  1. Groups that others depend on come first.
  2. Within a group, dependencies come first.
  3. Then come things that block the user's testing, then quick hitters, then the rest.
  4. Keep any order the user asked for.
- **Move items freely:** merge groups, split them, move items between them. Numbers stay put.
- **Planned work the user said to hold** goes in a group called `Parked`, last in the build list. Unplanned someday ideas go in Long-term ideas.

## Build ("do N", "do 41 to 44", "do <group>")

1. **Read.** Read `CLAUDE.md` and `docs/todo.md`, and find the items.
   - A dependency still in the list isn't done: stop and say so.
   - An item marked In progress belongs to another chat: ask first.
   - **An item with a decision waiting on the user is not built.** That means an `Open questions` line, a "Depends on" that names the user's pick or answer (for example "Matt's pick in question 83"), or a mock-up or sign-off the user hasn't given yet. Before building it, ask the user the question (with the options and a recommendation), wait for the answer, and record the decision: write the answer into the item, and add a changelog entry once it's built. When a build covers several items ("do <group>"), build the ones with no decision pending, ask about the rest, and say which were held. A decision the user already made in this chat counts as answered: record it and carry on. Never settle an open question with a default of your own.
2. **Claim.** Mark each item In progress.
3. **Plan.** Read the code and make a short plan.
   - Risk high, effort 4 or 5, or a project rule asking for sign-off: show the plan and wait for a yes.
   - Otherwise carry on.
4. **Build.**
   - Bugs in this item's own work get fixed as part of it.
   - Anything else you or the user notice goes in the Inbox, unless the user says "now".
5. **Check.**
   - Run the project's checks (see `CLAUDE.md`) and the item's "Done when".
   - If the project has tests and the logic changed, add a test.
   - If you can't check something yourself (a real device, a phone, how it looks), say so plainly.
6. **Docs.** Ask yourself: would any doc now mislead the next agent?
   - Search the docs (`grep`) for every file, function, setting or behaviour you changed, and fix what's out of date.
   - A new part of the code gets a line in `CLAUDE.md`'s map.
   - Keep edits small, and keep each doc's style.
7. **Changelog.** Add an entry to `docs/changelog.md` (format below), with a **Why** when a choice was made.
8. **Clear the list.**
   - Delete the item from `docs/todo.md`.
   - If the user needs to check it on the real thing, add a line under `## Waiting on you` naming its number and what to look at.
   - Update other items' "Depends on" lines.
9. **Commit.** One commit per item: the code, the docs, the changelog and the to-do change together. The message names the number ("Clock colon blinks in step (to do 54)").
10. **Report.** Say what changed, what to check, and what went into the Inbox. If 10 or more items have been finished since the `Last docs audit:` line, suggest an audit.

## Changelog format

```
## 2026-11-18
- **54. Short title.** What changed, from the user's side, in plain words. **Why:** the reason, when a choice was made.
```

Put the entry under today's date heading, adding that heading at the top if it isn't there. Entries are never edited later. A later change gets its own entry, and the newest one wins. The **Why** lines are where "remind me what we decided about X" gets answered, so search the changelog first, then `git log`.

## Waiting on you and Questions answered

- **"Done with N" or "N looks good":** delete that line or entry. If the answer, or what the user said about it, holds a decision, add a changelog entry first, so the decision isn't lost.
- **The user reports a problem with something waiting:** capture it as a bug (it's finished work, so no fix on the spot) and delete the waiting line.

## List

Show only open work:
- the `Waiting on you` lines;
- the titles of the questions answered;
- how many lines are in the Inbox;
- the build list as group names, each with its items' number, title and ratings.

Don't show finished work or paste the whole file.

## Tidy

Re-read the whole list, then:
- Regroup and reorder by the rules above.
- Drop "Depends on" numbers that are now finished (they're in the changelog).
- Fix "Where" lines that point at moved or renamed code.
- Mark items that no longer make sense. Don't delete them: ask.

Report the changes, then commit.

## Audit (docs check)

1. From the repo root, run `python3 <this skill's folder>/check_docs.py`. It lists file paths named in the docs that don't exist. Fix each one, or leave it if it's a path that's meant to be made later.
2. Read `CLAUDE.md` (and `README.md`, if there is one) against the code. Compare the features, the commands, the settings, and what each file is for.
3. Read the changelog entries since the last audit. Each one should show up in the docs where it matters.
4. Check that the open items' "Where" lines still point at real things.
5. Fix what's stale with small edits, keeping the structure and style. If `CLAUDE.md` has no map of the code, offer to write one.
6. Update the `Last docs audit:` line: the date, and the newest item number in the changelog.
7. Commit ("Docs audit: ...") and report what changed.

What goes where:
- **`CLAUDE.md`:** the map for agents: how it works, how to run and check it, the rules, the traps.
- **`README.md`:** for people, if the project has one.
- **`docs/changelog.md`:** what was done and why.
- **`docs/todo.md`:** what's open.

Don't start a new doc file unless a topic is too big for those. If you do, link it from `CLAUDE.md`.

## Setup

**A new project:**
1. Copy `templates/todo.md` and `templates/changelog.md` into `docs/`.
2. Add the block in `templates/claude-md-block.md` to `CLAUDE.md`. If there's no `CLAUDE.md`, create one with the block, and offer to write the map.
3. Commit.

**A project with its own to-do, changelog or ideas files:**
1. Convert them into the two files. Keep every open item, every changelog entry and every existing number.
2. Set `Next number:` one past the highest number used anywhere (search the docs and `git log`).
3. Find every link to a renamed or removed file (`grep`) and fix it, including in `CLAUDE.md`, whose old workflow text is replaced by the block.
4. Tell the user what moved, then commit.
