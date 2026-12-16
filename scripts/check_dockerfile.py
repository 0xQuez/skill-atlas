#!/usr/bin/env python3
"""Static checks for server/Dockerfile. Does not need Docker.

1. It does not COPY from out/, which is not in git, so a fresh clone can build it.
2. It copies every server/*.py, so modules app.py imports (tiers.py, evidence.py) are in the image.
3. It includes search_api.parquet, which the search endpoints read.
4. DUCKDB_MEMORY is at least 1GB (256MB ran out of memory on multi-word searches).
5. The unused hf_publish/space_api/Dockerfile (Docker Space) is gone; the API Space runs Gradio.
"""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
problems = []
df = os.path.join(ROOT, "server", "Dockerfile")
lines = [l.strip() for l in open(df, encoding="utf-8")]
code = "\n".join(l for l in lines if l and not l.startswith("#"))
copies = [l for l in lines if l.upper().startswith(("COPY ", "ADD "))]

if any(re.search(r"\bout/", c) for c in copies):
    problems.append("server/Dockerfile: COPY from out/, which is not in git, so a fresh clone cannot build it")
if not any(re.search(r"server/\*\.py", c) for c in copies):
    problems.append("server/Dockerfile: does not copy every server/*.py, so tiers.py or evidence.py would be missing")
if "search_api.parquet" not in code:
    problems.append("server/Dockerfile: search_api.parquet is not included")
m = re.search(r"DUCKDB_MEMORY=(\d+)\s*(MB|GB)", code)
if not m or (m.group(2) == "MB" and int(m.group(1)) < 1024):
    problems.append(f"server/Dockerfile: DUCKDB_MEMORY is {m.group(0).split('=')[1] if m else 'unset'}, needs at least 1GB")
if os.path.exists(os.path.join(ROOT, "hf_publish", "space_api", "Dockerfile")):
    problems.append("hf_publish/space_api/Dockerfile: unused Docker Space file is still present")

if problems:
    print("check_dockerfile: FAIL")
    for p in problems:
        print("  " + p)
    sys.exit(1)
print("check_dockerfile: OK")
