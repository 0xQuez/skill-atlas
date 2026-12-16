#!/usr/bin/env python3
"""Check that pipeline docs and scripts point at files that exist, and that scripts stay in the repo.

1. docs/pipeline.md does not name a root script that moved to archive/, and does not mention the
   retired post_embed.sh as if it still runs.
2. The sample-stage prototypes live in archive/, with archive/README.md.
3. No tracked script writes to a hardcoded /tmp path.
"""
import os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
problems = []
PROTOS = ["profile_sample.py", "neardup.py", "risk.py"]

for p in PROTOS:
    if os.path.exists(os.path.join(ROOT, p)):
        problems.append(f"{p}: sample-stage prototype is still at the repo root; it belongs in archive/")
    elif not os.path.exists(os.path.join(ROOT, "archive", p)):
        problems.append(f"archive/{p}: missing")
if not os.path.exists(os.path.join(ROOT, "archive", "README.md")):
    problems.append("archive/README.md: missing")

doc = open(os.path.join(ROOT, "docs", "pipeline.md"), encoding="utf-8").read()
for p in PROTOS:
    for m in re.finditer(r"(^|[^/\w])" + re.escape(p), doc):
        problems.append(f"docs/pipeline.md: names {p} at the repo root, but it is in archive/")
        break
if re.search(r"nohup \./post_embed\.sh|post_embed\.sh reruns", doc):
    problems.append("docs/pipeline.md: describes post_embed.sh as current, but it is retired")
if "nothing built or deployed yet" in doc:
    problems.append('docs/pipeline.md: still says "nothing built or deployed yet"')

tracked = subprocess.run(["git", "ls-files", "*.py", "*.sh", "*.mjs"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
for f in tracked:
    # eval/ is being reworked elsewhere; entrypoint.py downloads into /tmp on purpose, because
    # /data is often not writable on Hugging Face Spaces.
    if f.startswith("eval/") or f == "hf_publish/space_api/entrypoint.py":
        continue
    for n, line in enumerate(open(os.path.join(ROOT, f), encoding="utf-8", errors="replace"), 1):
        if re.search(r"['\"]/tmp/", line):
            problems.append(f"{f}:{n}: hardcoded /tmp path")

if problems:
    print("check_docs_paths: FAIL")
    for p in dict.fromkeys(problems):
        print("  " + p)
    sys.exit(1)
print("check_docs_paths: OK")
