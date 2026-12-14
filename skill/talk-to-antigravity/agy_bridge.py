#!/usr/bin/env python3
"""Let Claude Code ask questions of an Antigravity conversation, including one run in the
Antigravity desktop app, through Antigravity's command-line tool (agy).

Commands:
  doctor                             Show what was detected: platform, agy, data folders.
  list [--folder TEXT] [--limit N]   Desktop-app conversations: id, title, project folder.
  find ID                            What ID is (desktop or CLI conversation), its folder, and its imported copy.
  import ID [--wait SECONDS]         Open a terminal window to import desktop conversation ID into the CLI,
                                     then record which new CLI conversation is its copy.
  ask ID QUESTION                    Ask the conversation (via its copy) a question, read-only (plan mode).
                                     Saves the question and answer to <bridge home>/handoff/ID.md.

Works on Windows, WSL (with Antigravity installed on the Windows side), Linux and macOS.
Settings (all optional, as environment variables):
  AGY_BRIDGE_HOME    Folder for notes and the import record (default: <home>/agy-bridge,
                     where <home> is your Windows user folder on Windows and WSL).
  AGY_BRIDGE_AGY     Full path to agy / agy.exe, if it isn't found automatically.
  AGY_BRIDGE_GEMINI  Antigravity's data folder (default: <home>/.gemini).

It never changes Antigravity's own files: it reads copies of them. The only thing written
outside the bridge home is what agy itself writes when importing or answering.
"""
import argparse, datetime, functools, json, os, platform, shlex, shutil, sqlite3, subprocess, sys, tempfile, time
import urllib.parse

IS_WINDOWS = os.name == "nt"
IS_MAC = sys.platform == "darwin"
IS_WSL = not IS_WINDOWS and "microsoft" in platform.uname().release.lower()
WINDOWS_SIDE = IS_WINDOWS or IS_WSL          # Antigravity runs as a Windows program
AGY_NAME = "agy.exe" if WINDOWS_SIDE else "agy"
STEP_MATCH = 0.9                             # a copy must hold at least 90% of the original's steps


# ---------- paths ----------

def _run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw).stdout.strip()


@functools.lru_cache(None)
def _windows_env(name):
    """A Windows environment variable, read from WSL."""
    cmd = shutil.which("cmd.exe")
    return _run([cmd, "/c", f"echo %{name}%"], cwd=os.path.dirname(cmd)) if cmd else ""


def to_local(native):
    """A path as Antigravity sees it -> a path this script can open."""
    if IS_WSL and len(native) > 1 and native[1] == ":":
        return _run(["wslpath", "-u", native]) or native
    return native


def to_native(local):
    """A path this script can open -> a path Antigravity understands."""
    if IS_WSL and local.startswith("/"):
        return _run(["wslpath", "-w", local]) or local
    return local


@functools.lru_cache(None)
def user_home():
    if IS_WINDOWS:
        return os.environ.get("USERPROFILE") or os.path.expanduser("~")
    if IS_WSL:
        home = _windows_env("USERPROFILE")
        if home and "%" not in home:
            return to_local(home)
    return os.path.expanduser("~")


BRIDGE_HOME = os.environ.get("AGY_BRIDGE_HOME") or os.path.join(user_home(), "agy-bridge")
HANDOFF = os.path.join(BRIDGE_HOME, "handoff")
IMPORTS = os.path.join(BRIDGE_HOME, "imports.json")
GEMINI = os.environ.get("AGY_BRIDGE_GEMINI") or os.path.join(user_home(), ".gemini")
DESKTOP_DB = os.path.join(GEMINI, "antigravity", "conversation_summaries.db")
CLI_DB = os.path.join(GEMINI, "antigravity-cli", "conversation_summaries.db")
CLI_CONVS = os.path.join(GEMINI, "antigravity-cli", "conversations")


@functools.lru_cache(None)
def find_agy():
    if os.environ.get("AGY_BRIDGE_AGY"):
        return os.environ["AGY_BRIDGE_AGY"]
    candidates = [os.path.join(BRIDGE_HOME, "bin", AGY_NAME)]
    if IS_WINDOWS:
        candidates.append(os.path.join(os.environ.get("LOCALAPPDATA", ""), "agy", "bin", AGY_NAME))
    elif IS_WSL:
        local_app = _windows_env("LOCALAPPDATA")
        if local_app and "%" not in local_app:
            candidates.append(os.path.join(to_local(local_app), "agy", "bin", AGY_NAME))
    else:
        candidates.append(os.path.expanduser("~/.local/bin/agy"))
    for c in candidates:
        if c and os.path.isfile(c):
            return c
    return shutil.which(AGY_NAME) or shutil.which("agy") or ""


def agy_or_exit():
    agy = find_agy()
    if not agy:
        print(json.dumps({"error": "Antigravity's command-line tool (agy) was not found",
                          "fix": "install it (see the README), or set AGY_BRIDGE_AGY to its full path"}, indent=2))
        sys.exit(2)
    return agy


def uri_to_native(uri):
    p = urllib.parse.unquote(uri)
    for prefix in ("file:///", "file://"):
        if p.startswith(prefix):
            p = p[len(prefix):]
            break
    if len(p) > 1 and p[1] == ":":                     # Windows drive path
        return (p[0].upper() + p[1:]).replace("/", "\\")
    return p if p.startswith("/") else "/" + p


# ---------- reading Antigravity's data (always from copies) ----------

def _copy_and_open(db, tmp):
    for suffix in ("", "-wal", "-shm"):
        if os.path.exists(db + suffix):
            shutil.copyfile(db + suffix, os.path.join(tmp, "x.db" + suffix))
    return sqlite3.connect(os.path.join(tmp, "x.db"))


def read_rows(db):
    if not os.path.exists(db):
        return []
    tmp = tempfile.mkdtemp(prefix="agy_bridge_")
    try:
        con = _copy_and_open(db, tmp)
        con.row_factory = sqlite3.Row
        rows = [dict(r) for r in con.execute(
            "select conversation_id, title, step_count, last_modified_time, workspace_uris, "
            "app_data_dir, parent_conversation_id from conversation_summaries")]
        con.close()
        return rows
    except sqlite3.Error:
        return []
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def copy_steps(cid):
    """Number of steps stored in a CLI conversation."""
    path = os.path.join(CLI_CONVS, cid + ".db")
    if not os.path.exists(path):
        return 0
    tmp = tempfile.mkdtemp(prefix="agy_bridge_")
    try:
        con = _copy_and_open(path, tmp)
        n = con.execute("select count(*) from steps").fetchone()[0]
        con.close()
        return n
    except (sqlite3.Error, OSError):
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def cli_copy_ids():
    if not os.path.isdir(CLI_CONVS):
        return set()
    return {n[:-3] for n in os.listdir(CLI_CONVS) if n.endswith(".db")}


def folders(row):
    try:
        uris = json.loads(row.get("workspace_uris") or "[]")
    except ValueError:
        uris = []
    out = []
    for u in uris:
        native = uri_to_native(u)
        out.append({"path": native, "exists": os.path.isdir(to_local(native))})
    return out


def load_imports():
    if os.path.exists(IMPORTS):
        with open(IMPORTS, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_imports(data):
    os.makedirs(BRIDGE_HOME, exist_ok=True)
    with open(IMPORTS, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


# ---------- lookups ----------

def resolve(cid):
    """(kind, row, matches) for a full id or a unique prefix of at least 8 characters."""
    pool = [("desktop", r) for r in read_rows(DESKTOP_DB)]
    pool += [("cli", r) for r in read_rows(CLI_DB) if r.get("app_data_dir") == "antigravity-cli"]
    exact = [(k, r) for k, r in pool if r["conversation_id"] == cid]
    if exact:
        return exact[0][0], exact[0][1], 1
    if len(cid) >= 8:
        pref = [(k, r) for k, r in pool if r["conversation_id"].startswith(cid)]
        if len(pref) == 1:
            return pref[0][0], pref[0][1], 1
        if len(pref) > 1:
            return None, None, len(pref)
    if cid in cli_copy_ids():                  # on disk, not yet in the summary index
        return "cli", {"conversation_id": cid, "title": "", "workspace_uris": "[]",
                       "last_modified_time": "", "step_count": None}, 1
    return None, None, 0


def describe(cid):
    kind, row, n = resolve(cid)
    if kind is None:
        return {"id": cid, "kind": "unknown",
                "error": "ambiguous id prefix" if n > 1 else "no desktop or CLI conversation with this id"}
    full = row["conversation_id"]
    info = {"id": full, "kind": kind, "title": row.get("title") or "", "steps": row.get("step_count"),
            "last_modified": row.get("last_modified_time"), "folders": folders(row)}
    if kind == "cli":
        info["ask_with"] = full
        return info
    rec = load_imports().get(full)
    need = int((row.get("step_count") or 0) * STEP_MATCH)
    if rec and rec.get("copy_id") in cli_copy_ids() and copy_steps(rec["copy_id"]) >= need:
        info["copy_id"] = rec["copy_id"]
        info["imported_at"] = rec.get("imported_at")
        info["copy_stale"] = (rec.get("desktop_last_modified") or "") != (row.get("last_modified_time") or "")
        info["ask_with"] = rec["copy_id"]
    else:
        info["copy_id"] = None
        info["next_step"] = f"agy_bridge.py import {full}"
        if rec:
            info["note"] = f"the recorded copy {rec.get('copy_id')} is missing or isn't this conversation; import again"
    return info


# ---------- commands ----------

def cmd_doctor(a):
    agy = find_agy()
    print(json.dumps({
        "platform": "wsl" if IS_WSL else ("windows" if IS_WINDOWS else ("macos" if IS_MAC else "linux")),
        "agy": agy or None,
        "bridge_home": BRIDGE_HOME,
        "antigravity_data": GEMINI,
        "desktop_conversations_found": len(read_rows(DESKTOP_DB)),
        "cli_conversations_found": len(cli_copy_ids()),
        "problems": [p for p in (
            None if agy else "agy not found: install it or set AGY_BRIDGE_AGY",
            None if os.path.exists(DESKTOP_DB) else f"no desktop-app data at {DESKTOP_DB} (is the desktop app "
                                                    "installed and used on this account? set AGY_BRIDGE_GEMINI if elsewhere)",
        ) if p],
    }, indent=2))


def cmd_list(a):
    rows = sorted(read_rows(DESKTOP_DB), key=lambda r: r.get("last_modified_time") or "", reverse=True)
    if a.folder:
        rows = [r for r in rows if a.folder.lower() in " ".join(f["path"] for f in folders(r)).lower()]
    out = [{"id": r["conversation_id"], "title": r.get("title") or "(untitled)",
            "folder": ", ".join(f["path"] for f in folders(r)) or "(no project folder)",
            "steps": r.get("step_count"), "last_modified": r.get("last_modified_time"),
            "subagent_of": r.get("parent_conversation_id") or None}
           for r in rows[: a.limit or None]]
    print(json.dumps(out, indent=2))


def cmd_find(a):
    print(json.dumps(describe(a.id), indent=2))


def open_terminal(agy):
    """Open a new terminal window running agy in the bridge home. Returns False if it couldn't."""
    quiet = dict(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        if IS_WSL:
            subprocess.run(["cmd.exe", "/c", "start", "Antigravity import", "/D", to_native(BRIDGE_HOME),
                            to_native(agy)], cwd=BRIDGE_HOME, **quiet)
            return True
        if IS_WINDOWS:
            subprocess.run(["cmd", "/c", "start", "Antigravity import", "/D", BRIDGE_HOME, agy], **quiet)
            return True
        line = f"cd {shlex.quote(BRIDGE_HOME)} && {shlex.quote(agy)}"
        if IS_MAC:
            script = 'tell application "Terminal" to do script ' + json.dumps(line)
            subprocess.run(["osascript", "-e", script, "-e", 'tell application "Terminal" to activate'], **quiet)
            return True
        for term in (["x-terminal-emulator", "-e"], ["gnome-terminal", "--"], ["konsole", "-e"], ["xterm", "-e"]):
            if shutil.which(term[0]):
                subprocess.Popen(term + [agy], cwd=BRIDGE_HOME, start_new_session=True, **quiet)
                return True
    except OSError:
        pass
    return False


def cmd_import(a):
    agy = agy_or_exit()
    info = describe(a.id)
    if info["kind"] != "desktop":
        print(json.dumps({"error": "import works only for desktop-app conversations", "found": info}, indent=2))
        return 1
    full = info["id"]
    os.makedirs(BRIDGE_HOME, exist_ok=True)
    before = cli_copy_ids()
    started = datetime.datetime.now().isoformat(timespec="seconds")
    # Start agy plainly: pre-typing "/resume <id>" gets mangled by its slash-command autocomplete.
    opened = open_terminal(agy)
    where = ", ".join(f["path"] for f in info["folders"]) or "no project folder"
    steps = ("type /resume and press Enter. Open the Antigravity (desktop app) tab, pick '"
             f"{info['title'] or full}' (project folder: {where}), and answer y to import. Type nothing else. "
             "When the conversation's history shows, close the window.")
    if opened:
        steps = "In the new 'Antigravity import' window, " + steps
    else:
        steps = (f"Open a terminal, run: cd {shlex.quote(to_native(BRIDGE_HOME))} && "
                 f"{shlex.quote(to_native(agy))} -- then " + steps)
    need = max(1, int((info.get("steps") or 0) * STEP_MATCH))
    print(json.dumps({"status": "window opened" if opened else "open a terminal yourself", "id": full,
                      "title": info["title"], "user_steps": steps, "waiting_seconds": a.wait}), flush=True)
    deadline = time.time() + a.wait
    rejected, copy_id = {}, None
    while time.time() < deadline and copy_id is None:
        for c in sorted(cli_copy_ids() - before - set(rejected)):
            time.sleep(3)                          # let the import finish writing
            n = copy_steps(c)
            if n >= need:
                copy_id = c
                break
            rejected[c] = n
        if copy_id is None:
            time.sleep(3)
    if copy_id is None:
        print(json.dumps({"status": "no matching copy appeared", "expected_steps_at_least": need,
                          "new_conversations_not_matching": rejected,
                          "hint": "run import again and pick the conversation by its exact title in /resume"},
                         indent=2))
        return 1
    data = load_imports()
    data[full] = {"copy_id": copy_id, "title": info["title"], "folders": [f["path"] for f in info["folders"]],
                  "imported_at": started, "desktop_last_modified": info["last_modified"]}
    save_imports(data)
    print(json.dumps({"status": "imported", "id": full, "copy_id": copy_id}, indent=2))
    return 0


def cmd_ask(a):
    agy = agy_or_exit()
    info = describe(a.id)
    target = info.get("ask_with")
    if not target:
        print(json.dumps({"error": "nothing to ask yet", "found": info}, indent=2))
        return 1
    os.makedirs(HANDOFF, exist_ok=True)
    cmd = [agy, "-p", a.question, "--conversation", target, "--mode", "plan",
           "--output-format", "json", "--print-timeout", a.timeout]
    # Give the copy read access to the desktop conversation's own project folder(s).
    for f in (info["folders"] if info["kind"] == "desktop" else []):
        if f["exists"]:
            cmd += ["--add-dir", f["path"]]
    p = subprocess.run(cmd, cwd=BRIDGE_HOME, capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        result = json.loads(p.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        result = {"status": "ERROR", "response": "", "error": (p.stderr or p.stdout).strip()[-2000:]}
    result["asked_conversation"] = target
    result["original_id"] = info["id"]
    if info.get("copy_stale"):
        result["warning"] = "the desktop conversation changed after it was imported; the copy may be out of date"
    note = os.path.join(HANDOFF, info["id"] + ".md")
    with open(note, "a", encoding="utf-8") as f:
        if f.tell() == 0:
            f.write(f"# Hand-off: {info.get('title') or info['id']}\n\nOriginal id: {info['id']}  \n"
                    f"Asked through: {target}  \nProject folder: "
                    f"{', '.join(x['path'] for x in info['folders']) or '(none)'}\n")
        f.write(f"\n## Question ({datetime.datetime.now().isoformat(timespec='seconds')})\n\n{a.question}\n"
                f"\n## Answer\n\n{result.get('response') or '(no answer: ' + str(result.get('error')) + ')'}\n")
    result["saved_to"] = note
    print(json.dumps(result, indent=2))
    return 0 if result.get("status") != "ERROR" else 1


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor").set_defaults(fn=cmd_doctor)
    s = sub.add_parser("list"); s.add_argument("--folder"); s.add_argument("--limit", type=int, default=20)
    s.set_defaults(fn=cmd_list)
    s = sub.add_parser("find"); s.add_argument("id"); s.set_defaults(fn=cmd_find)
    s = sub.add_parser("import"); s.add_argument("id"); s.add_argument("--wait", type=int, default=600)
    s.set_defaults(fn=cmd_import)
    s = sub.add_parser("ask"); s.add_argument("id"); s.add_argument("question")
    s.add_argument("--timeout", default="600s"); s.set_defaults(fn=cmd_ask)
    a = ap.parse_args()
    sys.exit(a.fn(a) or 0)


if __name__ == "__main__":
    main()
