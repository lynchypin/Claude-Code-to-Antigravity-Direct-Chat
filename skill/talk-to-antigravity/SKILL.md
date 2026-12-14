---
name: talk-to-antigravity
description: Talk to a Google Antigravity conversation by its id, including one run in the Antigravity desktop app in any project folder, to learn what it worked out and ask it follow-up questions. Use when the user hands over an Antigravity conversation id or asks to find one.
---

The user gives you an Antigravity conversation id (or asks you to find one). Antigravity
worked on something in that conversation and has an answer. Everything goes through the
helper script `agy_bridge.py` in this skill's folder. Run it with `python3` (on Windows:
`python`), using the script's full path, from any folder:

    python3 <this skill's folder>/agy_bridge.py <command>

If anything fails, run `agy_bridge.py doctor` first. It shows where it found Antigravity's
command-line tool and data, and what is missing. Hand-off notes go to the bridge home it
reports (`<user folder>/agy-bridge/handoff`), not into the current project.

## 1. Find the conversation

    agy_bridge.py find <id>

The user usually copies the id in the desktop app: right-click the conversation, then
Copy > Conversation ID. A unique prefix of 8+ characters also works. If they have no id,
list the desktop app's conversations and let them pick by title and folder:

    agy_bridge.py list --limit 20
    agy_bridge.py list --folder <part of the project folder name>

`find` says:
- `kind: "cli"`: a command-line conversation. Ask it directly (step 3).
- `kind: "desktop"` with a `copy_id`: already imported. Go to step 3. If `copy_stale` is true,
  the desktop conversation has moved on since the import: tell the user and offer to import again.
- `kind: "desktop"` with no `copy_id`: import it first (step 2).
- `kind: "unknown"`: tell the user the id wasn't found, or the prefix is ambiguous.

## 2. Import a desktop conversation (needs the user, once per conversation)

Antigravity only answers questions about conversations in its command-line store, and
importing one from the desktop app can't be scripted. So:

    agy_bridge.py import <id>

Run it in the background, because it waits up to 10 minutes. It opens a terminal window
running Antigravity, or, if it can't, says what the user should run. Pass on its `user_steps`
to the user, which come down to:
1. Click in the window. Press Esc if a notice shows. If Antigravity asks whether to trust the
   folder, say yes.
2. Type /resume and press Enter. Type nothing else in that window.
3. Open the Antigravity (desktop app) tab, pick the conversation by its exact title (check the
   folder too), press Enter, and answer y to import.
4. When the conversation's history shows, close the window.

The script accepts only a copy about as long as the original, so a wrong pick is rejected
("no matching copy appeared"): then run the import again. `"status": "imported"` means it has
recorded which copy belongs to which desktop id.

## 3. Ask questions

    agy_bridge.py ask <id> "<question>"

Use the original desktop id; the script asks its copy. It runs read-only (`--mode plan`), gives
Antigravity read access to the conversation's project folder, and appends the question and
answer word for word to the note named in `saved_to`.

- First ask for its conclusion in full: reasoning, the evidence it saw, the files and screens
  involved, and what to avoid.
- Read `response`. If `status` is `ERROR`, report `error`. Tell the user about any
  `denied_actions` or `warning`.
- Ask follow-up questions the same way until you could explain it back accurately. Don't
  settle for a summary when a detail matters.
- Each answer can take many minutes and uses the user's Antigravity quota, so ask focused
  questions, and run `ask` in the background.

## 4. Then work

Tell the user in two or three sentences what you understood and what you'll do, then do the
work as you normally would, following the current project's own rules. Antigravity never edits
files. The desktop conversation itself is never changed; only its copy is.
