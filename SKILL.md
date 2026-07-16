---
name: recover-chat
description: Use when a Claude Code conversation is lost, missing, dead, closed, renamed, or "not showing up" and needs to be found and reopened. Covers remote-control sessions driven from claude.ai/code or the phone app, continuing yesterday's chat, recovering a chat by the name you gave it with /rename, finding a chat by a keyword you remember, telling apart two chats with the same id, and reopening with the latest messages intact. Triggers: "recover chat", "find my conversation", "lost session", "closed chat", "what did I name it", "resume remote session", "can't find the chat".
---

# recover-chat — find and reopen any lost Claude Code conversation

## The four truths this skill is built on

1. **Every conversation is a local file.** Every Claude Code chat, INCLUDING remote-control
   sessions you drove from claude.ai/code or the phone app, is saved on the computer that ran
   it, at `~/.claude/projects/<encoded-launch-directory>/<session-id>.jsonl`. "Remote control"
   is only HOW you reached the session. It is not WHERE it lives. Anyone who says remote
   sessions are not stored on the computer is wrong. The folder name is the launch directory
   with `\` and `:` replaced by `-`.

2. **The chat's NAME is stored locally too.** When you rename a chat with `/rename`, the name is
   written as the **very first line** of the transcript:
   `{"type":"custom-title","customTitle":"Your Name Here"}`. So you can find a chat BY ITS NAME,
   not just by a keyword you half-remember. This is the single most reliable way to identify a
   chat. (The name you see on claude.ai is the same string; this is its local copy.)

3. **Only the internal timestamp is trustworthy.** The file's OS "modified" date is corrupted by
   background indexing and will lie about when a chat was last used. The real clock is the
   `"timestamp"` field written INSIDE each message.

4. **A session id can exist in two folders.** If a chat's launch directory changed mid-life, it
   leaves a stale old copy in the first folder and the live copy in the new folder, both with
   the same id. **The copy with the NEWEST internal timestamp is the real one. You must resume
   from THAT copy's folder** — launch from the wrong folder and you reopen a frozen old branch.

## When this runs, do this

1. **Run the finder.** It scans EVERY project folder, reads each chat's name, ranks by true
   last-message time, dedupes the two-folder trap to the live copy, and prints the reopen command.

   ```bash
   python "$HOME/.claude/skills/recover-chat/scan.py" [query] [flags]
   ```
   (Use `"$HOME/..."` with quotes, not `"~/..."` — a quoted tilde does not expand, and home
   paths with a space break an unquoted tilde. On Windows use `py` or `python`.)

   | Goal | Command |
   |---|---|
   | Find by the NAME you gave it (best) | `scan.py --name "my project"` |
   | Look up ONE session, see all its copies | `scan.py --id 1a2b3c4d` |
   | Rank by a keyword you remember | `scan.py "voice notes"` |
   | Most-recent chats everywhere | `scan.py` |
   | Only chats active on a day | `scan.py --date 2026-07-15` |
   | Remote-control sessions only | `scan.py --remote` |
   | Show more rows | `scan.py --limit 40` |

   Run `scan.py --help` for all options.

2. **Identify by NAME, not by keyword count.** The finder shows each chat's name and its size in
   MB. Keyword HITS favor LONG chats — a big file mentions any word more often — so a huge
   unrelated chat can out-rank the real one on raw counts. Trust the NAME column and, when in
   doubt, `--id` the candidate to confirm.

3. **Confirm the match with the user.** Show the BEST MATCH block (name, session id, last-message
   time, remote yes/no, size, file, folder). If two chats are close, read the last few real
   messages of a candidate:
   ```bash
   tail -c 40000 "<file>.jsonl" | grep -o '"timestamp":"[^"]*"' | tail -3   # confirm timing
   ```

4. **Reopen it FROM the correct folder** (the step people get wrong — see truth #4):
   ```bash
   cd "<the FOLDER from the finder>"
   claude --resume <session-id>
   ```

5. **For a remote-control session** (so the user can keep driving it from claude.ai/code or the
   phone), relaunch it with remote control instead of the plain command. If a window/remote
   launcher is present (e.g. a `spawn-window.py` helper), resume through it, forcing the correct
   folder as the launch directory:
   ```bash
   python "<path>/spawn-window.py" window-remote '"<FOLDER>" --name <label> --resume <session-id>'
   ```
   Otherwise the plain `claude --resume` above still recovers the full conversation; it just is
   not remote-reachable until relaunched with remote control.

6. **Verify it came back.** Confirm the resumed session is alive and pointed at the right folder
   before telling the user it worked. Never claim success from assumption.

## Manual method (no script, any machine)

For a partner on another computer, or if the script is unavailable:

1. Go to `~/.claude/projects/` and look in **every** subfolder, not just the obvious one.
2. Read each candidate's name from its first line:
   `head -1 "<file>.jsonl"` and look for `"customTitle"`.
3. Rank by the **internal** last timestamp, not the file date:
   `tail -c 50000 "<file>.jsonl" | grep -o '"timestamp":"[^"]*"' | tail -1`
4. If unsure, count a remembered keyword: `grep -o -i "keyword" "<file>.jsonl" | wc -l`
   (remember: higher counts also just mean a bigger file).
5. If the same id shows up in two folders, the newest internal timestamp wins. Read the file's
   last `"cwd"` field to get its folder, `cd` there, and run `claude --resume <id>`.

## Why the live tools miss dead chats

`/window-find` and `/window-context` (and any tool keyed on a live session id) only work while
the session process is running. For a dead/closed chat they fail with "we don't have its
sessionId." That is expected — go straight to the files, which is what this skill does.

## Common mistakes

| Mistake | Fix |
|---|---|
| "Remote sessions aren't saved locally" | They are. Look in `~/.claude/projects/`. |
| "The name isn't stored anywhere" | It is — the first `custom-title` line of the transcript. |
| Ranking chats by raw keyword count | Big files win on raw counts. Identify by NAME; watch the MB column. |
| Sorting by the file's modified date | Sort by the internal `"timestamp"` field instead. |
| Only searching the current project folder | Scan every folder. Chats move when the launch dir changes. |
| Resuming from the wrong folder | Resume from the folder holding the NEWEST copy of that id. |
| Trusting a live tool on a dead chat | Those only work on live sessions. Go to the files. |

## Sharing this

The whole skill is two files: `SKILL.md` and `scan.py`. Copy the `recover-chat` folder into
someone's `~/.claude/skills/` directory. The finder uses only the Python standard library and
the standard `~/.claude/projects/` location, so it works on Windows, macOS, and Linux with no
setup and nothing machine-specific.

## Safety

Read-only about your history. `scan.py` never edits, moves, deletes, or launches anything — it
only reads and prints the command to run. Reopening a chat with `claude --resume` continues it;
it does not overwrite the record.
