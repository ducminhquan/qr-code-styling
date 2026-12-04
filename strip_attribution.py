#!/usr/bin/env python3
"""Rewrite only the commits that carry Claude attribution (and their descendants).

Run inside a bare/mirror clone. Commits that do not need to change keep their
hash and signature, so untouched upstream history stays identical.
Usage: python3 strip_attribution.py [--author]
  --author  also replace author/committer "Claude <noreply@anthropic.com>"
            with ducminhquan <8302236+ducminhquan@users.noreply.github.com>
"""
import re
import subprocess
import sys

REWRITE_AUTHOR = "--author" in sys.argv
PAT = re.compile(
    rb"^\s*(Co-Authored-By:\s*Claude.*|Claude-Session:.*|(\S+\s+)?Generated with \[?Claude Code.*"
    rb"|<?https://claude\.ai/code/session_\S*>?)\s*$",
    re.I,
)
CLAUDE_ID = b"Claude <noreply@anthropic.com>"
QUAN_ID = b"ducminhquan <8302236+ducminhquan@users.noreply.github.com>"


def git(*args, data=None):
    return subprocess.run(["git", *args], input=data, capture_output=True, check=True).stdout


def clean_message(msg):
    lines = msg.split(b"\n")
    kept = [l for l in lines if not PAT.match(l)]
    if len(kept) == len(lines):
        return msg
    return b"\n".join(kept).rstrip() + b"\n"


refs = [l.split(b" ") for l in git("for-each-ref", "--format=%(refname) %(objecttype) %(objectname)",
                                    "refs/heads", "refs/tags").splitlines()]
for name, typ, _ in refs:
    if typ != b"commit":
        sys.exit(f"annotated tag or non-commit ref not supported: {name.decode()}")

commits = git("rev-list", "--topo-order", "--reverse", *[r[0].decode() for r in refs]).split()
newmap = {}
changed = 0
for c in commits:
    raw = git("cat-file", "commit", c.decode())
    head, _, msg = raw.partition(b"\n\n")
    out, skip_sig = [], False
    for line in head.split(b"\n"):
        if skip_sig and line.startswith(b" "):
            continue
        skip_sig = False
        if line.startswith(b"parent "):
            p = line[7:]
            line = b"parent " + newmap.get(p, p)
        elif REWRITE_AUTHOR and (line.startswith(b"author ") or line.startswith(b"committer ")):
            line = line.replace(CLAUDE_ID, QUAN_ID)
        out.append(line)
    new_msg = clean_message(msg)
    new_head = b"\n".join(out)
    if new_head == head and new_msg == msg:
        newmap[c] = c
        continue
    # Content changed: the old signature no longer matches, drop it.
    final, skip_sig = [], False
    for line in out:
        if line.startswith(b"gpgsig") :
            skip_sig = True
            continue
        if skip_sig and line.startswith(b" "):
            continue
        skip_sig = False
        final.append(line)
    new = git("hash-object", "-t", "commit", "-w", "--stdin",
              data=b"\n".join(final) + b"\n\n" + new_msg).strip()
    newmap[c] = new
    changed += 1

updates = []
for name, _, sha in refs:
    if newmap[sha] != sha:
        updates.append(b"update " + name + b" " + newmap[sha] + b" " + sha)
if updates:
    git("update-ref", "--stdin", data=b"\n".join(updates) + b"\n")
print(f"commits rewritten: {changed} of {len(commits)}; refs moved: {len(updates)} of {len(refs)}")
for u in updates:
    print("  " + u.split(b" ")[1].decode())
