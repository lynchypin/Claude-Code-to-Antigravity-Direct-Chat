# FAQ

Run `agy_bridge.py doctor` first for most problems. It shows the platform it detected, where it
found `agy` and Antigravity's data, and what's missing.

## General

**Why can't Claude Code just join my open desktop conversation?**
Antigravity offers no way for another program to join a live desktop conversation. The closest
thing is its command-line tool, which can import a copy with the full history and answer
questions about it.

**Why do I have to import by hand? Can't it use the id directly?**
No. `agy -p ... --conversation <desktop id>` fails with `trajectory not found` until the
conversation is imported, and `agy` refuses `/resume` when it runs without a window. Pre-typing
`/resume <id>` into a new window doesn't work either: `agy`'s autocomplete swaps it for
another command. So you pick the conversation once in `/resume`.

**I picked the wrong conversation in `/resume`. What now?**
Nothing is recorded: the skill only accepts a copy about as long as the original, and says
`no matching copy appeared`. Ask Claude Code to import again. The wrong import stays in `agy`'s
list. Remove it with `agy conversations clean <its id>`, after a `--dry-run`.

**Claude Code says `Unknown command: /talk-to-antigravity`.**
The skill isn't where Claude Code looks. It must be in `~/.claude/skills/talk-to-antigravity/`
(on Windows: `%USERPROFILE%\.claude\skills\talk-to-antigravity\`), or in the current project's
`.claude/skills/`. Start a new Claude Code session after copying it.

**Where do I find a conversation's id?**
In the desktop app: right-click the conversation, then Copy → Conversation ID. Or ask Claude Code
to list your Antigravity conversations (`agy_bridge.py list`, optionally with `--folder <name>`).

**Does it change my desktop conversations?**
No. It reads a temporary copy of Antigravity's conversation index, and questions go to the
imported copy in read-only plan mode. The desktop conversation is never touched.

**An answer takes ages.**
That's Antigravity, not the skill: a short question took about 19 minutes in testing. Ask focused
questions, and let Claude Code run them in the background.

**Where are the answers saved?**
In `<your user folder>/agy-bridge/handoff/<id>.md`, one note per conversation, word for word.
Change the folder with `AGY_BRIDGE_HOME`.

## Windows

**Which Python do I need?**
Python 3.8 or later from python.org or `winget install Python.Python.3.12`. If `python` opens
the Microsoft Store, the Store's placeholder is first on your PATH: install real Python, or turn
off the `python.exe` alias in Settings → Apps → Advanced app settings → App execution aliases.

**I use Claude Code in WSL. Where does `agy` go?**
On the **Windows** side, installed from Windows PowerShell. It only sees the desktop app's
conversations when it runs on the same Windows account as the app. A copy installed inside WSL
can't see them. WSL runs the Windows `agy.exe` directly, and the skill finds your Windows user
folder by itself.

**`doctor` says `agy` wasn't found.**
Check where it was installed: by default `%LOCALAPPDATA%\agy\bin\agy.exe`, or
`%USERPROFILE%\agy-bridge\bin\agy.exe` if you followed the README. If it's elsewhere, set
`AGY_BRIDGE_AGY` to its full path. In WSL, use the `/mnt/c/...` form.

**I installed `agy` from an app's built-in terminal and now it's missing.**
Some sandboxed apps give their terminal a private copy of `%LOCALAPPDATA%`, so an install made
there is invisible elsewhere. Install from a normal PowerShell window instead.

**Windows blocked `agy.exe`, or PowerShell won't run the installer.**
If Smart App Control or your organisation's Application Control blocks `agy.exe`, the skill
can't work on that PC. Don't try to get around the block. If PowerShell won't run the
installer (execution policy), use Google's CMD installer from the Antigravity download page.

**The import window doesn't open.**
The skill opens it with `cmd /c start`. If that's blocked, the skill prints the command to run
yourself: open a terminal, `cd` to the folder it names, run `agy.exe`, then follow the same
`/resume` steps.

## Ubuntu / Linux and macOS

**Where does `agy` go?**
Google's installer puts it in `~/.local/bin/agy`, and the skill looks there first. Elsewhere,
set `AGY_BRIDGE_AGY`. The Linux and macOS installer has no `--skip-path` option, so it may add
`~/.local/bin` to your shell profile.

**`doctor` says there is no desktop-app data.**
The skill expects the desktop app's conversation index at
`~/.gemini/antigravity/conversation_summaries.db`. That's where it is on Windows; on Linux and
macOS it hasn't been confirmed yet. If yours is elsewhere, set `AGY_BRIDGE_GEMINI` to the folder
holding `antigravity/` and `antigravity-cli/`, and please open an issue saying where it was.

**The import window doesn't open.**
On Linux the skill tries `x-terminal-emulator`, `gnome-terminal`, `konsole`, then `xterm`. On
macOS it opens Terminal.app, which asks once for permission to be controlled. Without a desktop
session (over SSH, say), it prints the command to run yourself: `cd` to the folder it names, run
`agy`, then follow the same `/resume` steps.

**macOS says `agy` is from an unidentified developer.**
Google's installer clears the quarantine flag. If you copied `agy` yourself, reinstall it with
the installer.
