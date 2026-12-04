#!/usr/bin/env python3
"""Strip Claude attribution lines from PR descriptions. Usage: clean_pr_bodies.py OWNER/REPO [--apply]"""
import json, re, subprocess, sys

repo, apply = sys.argv[1], "--apply" in sys.argv
PAT = re.compile(r"^\s*(<!-- claude-projects-attribution:.*-->|_Requested by .*claude\.ai/code/project.*_"
                 r"|.*Generated (with|by) \[?Claude Code.*|<?https://claude\.ai/code/session_\S*>?"
                 r"|Co-Authored-By: Claude.*|Claude-Session:.*)\s*$", re.I)

def gh(*a, data=None):
    return subprocess.run(["gh", "api", *a], input=data, capture_output=True, text=True, check=True).stdout

prs = json.loads(gh(f"repos/{repo}/pulls?state=all&per_page=100"))
for pr in sorted(prs, key=lambda p: p["number"]):
    body = pr.get("body") or ""
    lines = body.replace("\r\n", "\n").split("\n")
    kept = [l for l in lines if not PAT.match(l)]
    if len(kept) == len(lines):
        continue
    text = "\n".join(kept).strip()
    text = re.sub(r"\n+-{3,}\s*$", "", text).strip()  # trailing '---' left before the footer
    print(f"PR #{pr['number']}: remove {len(lines) - len(kept)} line(s)")
    if apply:
        gh("-X", "PATCH", f"repos/{repo}/pulls/{pr['number']}", "--input", "-", data=json.dumps({"body": text}))
