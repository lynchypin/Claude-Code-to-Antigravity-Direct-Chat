# Claude Code to Antigravity Direct Chat

A [Claude Code](https://claude.com/claude-code) skill that lets Claude Code ask questions of a
[Google Antigravity](https://antigravity.google) conversation, including one you ran in the
Antigravity **desktop app**, in any project folder.

You work on something with Antigravity. When it has an answer, you copy the conversation's id,
give it to Claude Code, and Claude Code asks Antigravity what it concluded and why. It asks
follow-up questions until it's clear, then does the work. Nothing is retold by you, and nothing
is summarised away.

```text
/talk-to-antigravity 1a2b3c4d-0000-4000-8000-123456789abc: what did it conclude? Then fix it.
```

## How it works

- Antigravity's command-line tool, `agy`, can answer a question about a saved conversation
  without opening it (`agy -p "<question>" --conversation <id>`).
- `agy` only knows its own conversations. A desktop-app conversation has to be **imported**
  into it once, with `/resume` in an `agy` window. Google offers no way to script that, so the
  skill opens the window and you pick the conversation (about 10 seconds of your time).
- An imported copy gets a new id and no link back to the original. The skill records which copy
  belongs to which desktop conversation, and checks it really is the right one.
- Questions run in Antigravity's read-only plan mode, with read access to the conversation's
  own project folder. Every question and answer is saved to a Markdown note.
- The skill reads Antigravity's local conversation index from a temporary copy, so it never
  changes the desktop app's data.

## What you need

- Claude Code, and the Antigravity desktop app (signed in) on the same computer and user account.
- Antigravity's command-line tool, `agy`, installed for the same user (step 1 below).
- Python 3.8 or later: `python3` on Linux, macOS and WSL, `python` on Windows.

| Setup | Status |
|---|---|
| Windows, with Claude Code in **WSL** | Tested end to end |
| Windows, with Claude Code on **Windows** | Tested: finding conversations. Import and asking use the same steps. |
| **Ubuntu** / Linux desktop | Supported, not yet tested |
| **macOS** | Supported, not yet tested |

## Install

### Windows, with Claude Code on Windows

In PowerShell:

1. Install `agy` into its own folder, without changing your PATH:
   ```powershell
   & ([scriptblock]::Create((irm https://antigravity.google/cli/install.ps1))) --dir "$env:USERPROFILE\agy-bridge\bin" --skip-path --skip-aliases
   ```
   Or use Google's standard command, `irm https://antigravity.google/cli/install.ps1 | iex`. The
   skill finds `agy` in either place.
2. Install the skill:
   ```powershell
   git clone https://github.com/lynchypin/Claude-Code-to-Antigravity-Direct-Chat.git
   ```
   ```powershell
   New-Item -ItemType Directory -Force "$env:USERPROFILE\.claude\skills" | Out-Null; Copy-Item -Recurse -Force .\Claude-Code-to-Antigravity-Direct-Chat\skill\talk-to-antigravity "$env:USERPROFILE\.claude\skills\"
   ```
3. Check it:
   ```powershell
   python "$env:USERPROFILE\.claude\skills\talk-to-antigravity\agy_bridge.py" doctor
   ```
   `problems` should be empty.

### Windows, with Claude Code in WSL (Ubuntu on Windows)

The desktop app runs on Windows, so `agy` must be installed on the **Windows** side. WSL runs it
from there.

1. In **Windows PowerShell**, run step 1 from the Windows section above.
2. In **WSL**:
   ```bash
   git clone https://github.com/lynchypin/Claude-Code-to-Antigravity-Direct-Chat.git
   mkdir -p ~/.claude/skills && cp -r Claude-Code-to-Antigravity-Direct-Chat/skill/talk-to-antigravity ~/.claude/skills/
   python3 ~/.claude/skills/talk-to-antigravity/agy_bridge.py doctor
   ```
   `platform` should say `wsl` and `problems` should be empty.

### Ubuntu / Linux, and macOS

1. Install `agy` with Google's installer. It puts `agy` in `~/.local/bin`:
   ```bash
   curl -fsSL https://antigravity.google/cli/install.sh | bash
   ```
2. Install the skill and check it:
   ```bash
   git clone https://github.com/lynchypin/Claude-Code-to-Antigravity-Direct-Chat.git
   mkdir -p ~/.claude/skills && cp -r Claude-Code-to-Antigravity-Direct-Chat/skill/talk-to-antigravity ~/.claude/skills/
   python3 ~/.claude/skills/talk-to-antigravity/agy_bridge.py doctor
   ```

Installed this way, the skill works in every project. To try it in one project only, copy
`skill/talk-to-antigravity` into that project's `.claude/skills/` folder instead.

## Use it

1. **Copy the id.** In the Antigravity desktop app, right-click the conversation, choose
   **Copy → Conversation ID**, and note its exact title.
2. **Hand it over.** In Claude Code, in any project:
   ```text
   /talk-to-antigravity <id>: what did it conclude?
   ```
   Allow the `python` and `agy` commands if Claude Code asks.
3. **Import it, the first time only.** A window opens running Antigravity:
   1. Press Esc if a notice shows. If Antigravity asks whether to trust the folder, say yes.
   2. Type `/resume` and press Enter. Type nothing else in this window.
   3. Open the **Antigravity (desktop app)** tab and pick the conversation by its exact title.
   4. Answer `y`, wait for its history to show, then close the window.
4. **Let Claude Code work.** It asks Antigravity its questions (each can take several minutes),
   then gets on with the task. Answers are saved in `<your user folder>/agy-bridge/handoff/<id>.md`.

Follow-up questions about the same conversation need no new import. If you carry on in the
desktop conversation afterwards, Claude Code says the copy is out of date: repeat steps 2–3.

## Limits

- **One manual step per conversation:** the `/resume` import. `agy` refuses desktop ids
  until a conversation is imported, and refuses `/resume` when it runs without a window.
- **A copy, not the live conversation:** questions go to the copy, so the desktop app doesn't
  show them.
- **Slow and quota-hungry:** one short question took about 19 minutes and 88,000 tokens in
  testing, and `agy`'s `--print-timeout` didn't cut it short. Both apps' plans are used:
  Antigravity's answers count against your Antigravity plan.
- **Undocumented storage:** the skill reads Antigravity's local conversation index
  (`~/.gemini/antigravity/conversation_summaries.db`). A future Antigravity update could change it.

## Settings

Optional environment variables:

| Variable | What it does | Default |
|---|---|---|
| `AGY_BRIDGE_HOME` | Folder for notes and the import record | `<user folder>/agy-bridge` (on WSL, your **Windows** user folder) |
| `AGY_BRIDGE_AGY` | Full path to `agy` / `agy.exe` | Found automatically |
| `AGY_BRIDGE_GEMINI` | Antigravity's data folder | `<user folder>/.gemini` |

## Uninstall

1. Delete the skill folder: `~/.claude/skills/talk-to-antigravity`, or on Windows
   `%USERPROFILE%\.claude\skills\talk-to-antigravity`.
2. Delete `<user folder>/agy-bridge`, which holds the notes and the import record (and `agy`,
   if you installed it there).
3. Optionally, delete imported copies with `agy conversations clean <id>`. Preview first with
   `--dry-run`. Never touch `~/.gemini/antigravity`: it's the desktop app's own data.

## FAQ

See [FAQ.md](FAQ.md), with sections for Windows and Ubuntu/macOS.

## Licence and terms

MIT, see [LICENSE](LICENSE). This project isn't made or endorsed by Google or Anthropic. It
calls Google's own, unmodified `agy` tool under your account. Check Antigravity's terms for
your plan before you use it.
