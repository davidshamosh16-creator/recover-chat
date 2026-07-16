# recover-chat

A tiny, dependency-free tool that **finds and reopens lost, closed, dead, or renamed
Claude Code conversations** — including remote-control sessions you drove from
claude.ai/code or the phone app.

It ships as a [Claude Code skill](https://docs.anthropic.com/en/docs/claude-code) (type
`/recover-chat` and Claude runs it for you), and the finder also works as a plain command
you can run yourself on any machine.

## The problem it solves

People lose Claude Code chats and think they're gone. Common beliefs that are simply false:

- *"Remote-control sessions aren't saved on my computer."*
- *"The chat's name is gone, there's no way to tell which one it was."*
- *"The window closed, so the conversation is dead."*

None of that is true. Every conversation is a local file, the name you gave it is stored
locally too, and any of them can be reopened with the full history intact. This tool knows
where to look and hands you the exact command to bring a chat back.

## The four truths it's built on

1. **Every conversation is a local file.** Every Claude Code chat, including remote-control
   ones, is saved on the machine that ran it at
   `~/.claude/projects/<encoded-launch-directory>/<session-id>.jsonl`. "Remote control" is how
   you reached it, not where it lives.

2. **The chat's name is stored locally.** `/rename` writes the name as the first line of the
   transcript (`{"type":"custom-title","customTitle":"..."}`), so you can find a chat *by name*.

3. **Only the internal timestamp is trustworthy.** A file's OS "modified" date gets rewritten by
   background indexing and lies about when a chat was last used. The real clock is the
   `"timestamp"` inside each message.

4. **A session id can live in two folders.** If a chat's working directory changed, it leaves a
   stale copy in the old folder and the live copy in the new one, sharing one id. The newest
   internal timestamp is the real one, and you must reopen it *from that folder*, or you get the
   frozen old branch.

## Install

Copy the `recover-chat` folder into your Claude Code skills directory:

```bash
git clone https://github.com/davidshamosh16-creator/recover-chat.git \
  ~/.claude/skills/recover-chat
```

That's it. No dependencies — just Python 3 (standard library only). Works on Windows
(Git Bash), macOS, and Linux.

## Usage

Inside Claude Code, just say `/recover-chat` (optionally with a name or keyword) and it runs.

Or run the finder directly:

```bash
python ~/.claude/skills/recover-chat/scan.py --name "my project"   # find by the name you gave it
python ~/.claude/skills/recover-chat/scan.py --id 1a2b3c4d         # look up one session + all its copies
python ~/.claude/skills/recover-chat/scan.py "voice notes"         # rank by a keyword you remember
python ~/.claude/skills/recover-chat/scan.py                       # most-recent chats everywhere
python ~/.claude/skills/recover-chat/scan.py --date 2026-07-15     # chats active on a day
python ~/.claude/skills/recover-chat/scan.py --remote              # remote-control sessions only
```

> On Windows, if your home path has a space, quote it: `python "$HOME/.claude/skills/recover-chat/scan.py"`.

The finder prints a ranked table (name, last message, remote flag, size, id) and a **BEST MATCH**
block with the file, the correct folder, and the ready-to-run reopen command:

```
cd "<the folder it tells you>"
claude --resume <session-id>
```

### Identify by name, not by keyword count

Keyword hit-counts favor **long** chats — a big transcript mentions any word more often — so
the finder shows each chat's size in MB and treats keyword rank as a hint. The **name** (and the
`--id` lookup) is the reliable identifier.

## Safety

The finder is strictly read-only about your history. It never edits, moves, deletes, or launches
anything — it only reads the files and prints the command for you to run. Reopening a chat with
`claude --resume` continues it; it does not overwrite the record.

## License

MIT — see [LICENSE](LICENSE).
