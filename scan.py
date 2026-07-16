#!/usr/bin/env python3
"""
scan.py -- find lost / dead / "missing" Claude Code conversations on THIS computer,
identify them by the NAME you gave them, and print the exact command to reopen the
right one.

THE CORE TRUTHS THIS TOOL IS BUILT ON
-------------------------------------
1. Every Claude Code conversation -- INCLUDING remote-control sessions you drove from
   claude.ai/code or the phone app -- is saved as a local .jsonl file on the machine
   that actually ran the session:
       ~/.claude/projects/<encoded-launch-directory>/<session-id>.jsonl
   "Remote control" is only HOW you reached it, not WHERE it lives. It is local.

2. The NAME you gave a chat with /rename is stored locally too, as the very first line
   of the transcript: a {"type":"custom-title","customTitle":"..."} entry. So you can
   recover a chat BY ITS NAME, not just by a keyword you half-remember.

3. The only reliable clock is the "timestamp" field written INSIDE each message. The
   file's OS "modified" date is corrupted by background indexing -- never trust it.

4. The same session id can live in TWO folders: a stale old branch and the live copy.
   The copy with the NEWEST internal timestamp is the real one. Resume from THAT folder.

Usage:
  python scan.py                          # 20 most-recent conversations, everywhere
  python scan.py "voca"                   # rank by keyword, best match first
  python scan.py --name "my project"      # find by the NAME you gave the chat
  python scan.py --id 1a2b3c4d            # look up ONE session: its name, copies, command
  python scan.py "voca" --date 2026-07-15 # only chats active that day
  python scan.py --remote                 # remote-control sessions only
  python scan.py --limit 40               # show more rows

Read-only. It never edits, deletes, moves, or launches anything. It only tells you
what to run. Works anywhere Claude Code runs (Windows Git Bash, macOS, Linux).
"""
import os, sys, json, glob, argparse

PROJECTS = os.path.join(os.path.expanduser("~"), ".claude", "projects")
KW_SCAN_CAP = 120 * 1024 * 1024   # cap keyword scan at 120MB/file so huge logs stay fast


def tail_bytes(path, n):
    with open(path, "rb") as f:
        try:
            f.seek(-n, os.SEEK_END)
        except OSError:
            f.seek(0)
        return f.read()


def head_bytes(path, n):
    with open(path, "rb") as f:
        return f.read(n)


def json_unescape(raw):
    try:
        return json.loads('"' + raw + '"')
    except Exception:
        return raw.replace("\\\\", "\\")


def last_field(blob, field):
    """Last value of a "field":"..." occurrence in a bytes blob, JSON-unescaped."""
    key = ('"%s":"' % field).encode()
    idx = blob.rfind(key)
    if idx == -1:
        return None
    start = idx + len(key)
    i = start
    while i < len(blob):
        if blob[i:i+1] == b'\\':
            i += 2
            continue
        if blob[i:i+1] == b'"':
            break
        i += 1
    return json_unescape(blob[start:i].decode("utf-8", "replace"))


def custom_title(path):
    """The NAME set with /rename. Stored as the first line of the transcript:
    {"type":"custom-title","customTitle":"..."}. Returns None if never renamed."""
    with open(path, "rb") as f:
        first = f.readline(65536)
    try:
        o = json.loads(first)
        if o.get("type") == "custom-title":
            return o.get("customTitle")
    except Exception:
        pass
    return None


def first_user_text(path):
    """Best-effort snippet of the first real user message (shown when a chat has no name)."""
    blob = head_bytes(path, 20000).decode("utf-8", "replace")
    for line in blob.splitlines():
        try:
            o = json.loads(line)
        except Exception:
            continue
        m = o.get("message") or {}
        if m.get("role") != "user":
            continue
        c = m.get("content")
        if isinstance(c, str):
            t = c
        elif isinstance(c, list):
            t = " ".join(b.get("text", "") for b in c if isinstance(b, dict))
        else:
            continue
        t = t.strip().replace("\n", " ")
        if t and not t.startswith("<") and "This session is being continued" not in t:
            return t[:70]
    return ""


def label(path):
    """What to show as the chat's identity: its name if it has one, else its opener."""
    ct = custom_title(path)
    if ct:
        return ct, True
    return first_user_text(path), False


def last_timestamp(path):
    return last_field(tail_bytes(path, 60000), "timestamp") or ""


def last_cwd(path):
    """The launch directory the file ends on -- the folder you must resume FROM.
    A conversation can change cwd mid-life, so the LAST cwd is the correct one."""
    return last_field(tail_bytes(path, 60000), "cwd") \
        or last_field(head_bytes(path, 20000), "cwd") or ""


def is_remote(path):
    if b"remote-control" in head_bytes(path, 1024 * 1024):
        return True
    return b"remote-control" in tail_bytes(path, 1024 * 1024)


def size_mb(path):
    try:
        return os.path.getsize(path) / (1024 * 1024)
    except OSError:
        return 0.0


def keyword_count(path, kw):
    """Case-insensitive occurrence count, streamed, capped for huge files.
    NOTE: raw counts favor LONG chats -- a big file mentions anything more often.
    Treat keyword rank as a hint; the chat NAME is the reliable identifier."""
    needle = kw.lower().encode("utf-8")
    total, scanned, tail = 0, 0, b""
    with open(path, "rb") as f:
        while scanned < KW_SCAN_CAP:
            chunk = f.read(4 * 1024 * 1024)
            if not chunk:
                break
            scanned += len(chunk)
            buf = (tail + chunk).lower()
            total += buf.count(needle)
            tail = chunk[-len(needle):] if len(needle) > 1 else b""
    return total


def gather(args):
    files = glob.glob(os.path.join(PROJECTS, "*", "*.jsonl"))
    rows = []
    for f in files:
        try:
            sid = os.path.splitext(os.path.basename(f))[0]
            if args.id and not sid.startswith(args.id):
                continue
            ts = last_timestamp(f)
            if args.date and not ts.startswith(args.date):
                continue
            name, named = label(f)
            if args.name and args.name.lower() not in (name or "").lower():
                continue
            remote = is_remote(f)
            if args.remote and not remote:
                continue
            hits = keyword_count(f, args.keyword) if args.keyword else 0
            if args.keyword and hits == 0:
                continue
            rows.append({
                "file": f, "ts": ts, "hits": hits, "remote": remote,
                "cwd": last_cwd(f), "sid": sid, "name": name, "named": named,
                "mb": size_mb(f),
            })
        except Exception:
            continue
    return rows


def resume_block(r):
    out = []
    out.append("  NAME    : %s" % (r["name"] if r["named"] else "(unnamed) " + (r["name"] or "")))
    out.append("  Session : %s" % r["sid"])
    out.append("  Last msg: %s" % (r["ts"][:19] or "unknown"))
    out.append("  Remote  : %s     Size: %.1f MB" % ("yes" if r["remote"] else "no", r["mb"]))
    out.append("  FILE    : %s" % r["file"])
    out.append("  FOLDER  : %s" % (r["cwd"] or "(unknown -- open the FILE above to read its cwd)"))
    out.append("\nTO REOPEN IT (run FROM the folder above so you get the up-to-date copy):")
    if r["cwd"]:
        out.append('  cd "%s"' % r["cwd"])
        out.append("  claude --resume %s" % r["sid"])
    else:
        out.append("  Open the FILE, read its \"cwd\" field, cd there, then: claude --resume %s" % r["sid"])
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(add_help=True, description="Find and reopen lost Claude Code chats.")
    ap.add_argument("keyword", nargs="?", default=None, help="rank chats by how often this term appears")
    ap.add_argument("--name", help="find chats whose /rename NAME contains this text")
    ap.add_argument("--id", help="look up ONE session by id prefix (shows name + every copy)")
    ap.add_argument("--date", help="only chats whose last message is on YYYY-MM-DD")
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--remote", action="store_true", help="remote-control sessions only")
    args = ap.parse_args()

    if not os.path.isdir(PROJECTS):
        print("No Claude projects folder found at %s" % PROJECTS)
        return 1

    rows = gather(args)

    # --id: show EVERY copy of that session (this is how you see the two-folders trap).
    if args.id:
        if not rows:
            print("No session found with id starting %s" % args.id)
            return 0
        rows.sort(key=lambda r: r["ts"], reverse=True)
        print("\nAll copies of session %s (newest first -- resume the TOP one):" % args.id)
        for r in rows:
            print("  %-19s  %-30s  %s" % (r["ts"][:19], (r["name"] or "(unnamed)")[:30], r["cwd"]))
        print("\n" + "=" * 100 + "\nBEST (live) COPY\n" + resume_block(rows[0]))
        return 0

    # Dedupe by session id, keeping the NEWEST copy (the live one).
    best = {}
    for r in rows:
        cur = best.get(r["sid"])
        if cur is None or r["ts"] > cur["ts"]:
            best[r["sid"]] = r
    rows = list(best.values())

    if args.keyword:
        rows.sort(key=lambda r: (r["hits"], r["ts"]), reverse=True)
    else:
        rows.sort(key=lambda r: r["ts"], reverse=True)
    rows = rows[:args.limit]

    if not rows:
        print("No matching conversations found.")
        return 0

    print("\n%-19s %6s %3s %6s  %-8s  %s"
          % ("LAST MESSAGE", "HITS", "RMT", "MB", "SESSION", "NAME (or first message)"))
    print("-" * 108)
    for r in rows:
        nm = r["name"] or ""
        if not r["named"] and nm:
            nm = "» " + nm            # » marks an unnamed chat shown by its opener
        print("%-19s %6s %3s %6.0f  %-8s  %s"
              % (r["ts"][:19], r["hits"] if args.keyword else "-",
                 "yes" if r["remote"] else "", r["mb"], r["sid"][:8], nm[:60]))

    print("\n" + "=" * 100 + "\nBEST MATCH\n" + resume_block(rows[0]))
    print("\nTip: the NAME is the reliable identifier. Keyword HITS favor long chats "
          "(bigger MB = more incidental mentions), so use them only as a hint.")
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(main())
