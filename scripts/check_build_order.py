#!/usr/bin/env python3
"""Check that the Makefile runs every pipeline stage, in an order that keeps its inputs valid.

Reads the commands `make -n all` would run (nothing is executed) and checks:
1. Every stage script appears.
2. Each stage comes after the stages that write its inputs.
3. cluster.py never runs after refine_pairs.py. cluster.py rewrites pairs.parquet without the
   `kind` column, and recluster.py, malicious_source.py, verdict.py and emb_examples.py need `kind`.
4. post_embed.sh is gone (it waited on a hardcoded PID and skipped the refinement and safety stages).
"""
import os, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
problems = []

# stage -> stages that must run before it
NEEDS = {
    "ingest.py": [],
    "export_text.py": ["ingest.py"],
    "minhash.py": ["export_text.py"],
    "prep_embed.py": ["cluster.py"],
    "embed.py": ["prep_embed.py"],
    "snapshot": ["cluster.py", "embed.py", "slop.py"],
    "embed_body.py": ["snapshot"],
    "body_lang.py": ["snapshot"],
    "refine_pairs.py": ["embed_body.py", "body_lang.py", "snapshot"],
    "recluster.py": ["refine_pairs.py"],
    "score.py": ["export_text.py"],
    "risk_v2.py run": ["score.py"],
    "risk_v2b.py": ["score.py"],
    "risk_v2c.py": ["risk_v2b.py"],
    "risk_v2.py merge": ["risk_v2.py run", "risk_v2c.py"],
    "malicious_source.py": ["refine_pairs.py", "recluster.py"],
    "verdict.py": ["risk_v2.py merge", "malicious_source.py", "slop.py", "recluster.py"],
    "emb_examples.py": ["refine_pairs.py"],
    "server/build_search.py": ["verdict.py"],
    "build_data.py": ["server/build_search.py"],
}

if not os.path.exists(os.path.join(ROOT, "Makefile")):
    problems.append("Makefile: missing")
if os.path.exists(os.path.join(ROOT, "post_embed.sh")):
    problems.append("post_embed.sh: still present; the Makefile replaces it")

cmds = []
if not problems and shutil.which("make"):
    r = subprocess.run(["make", "-n", "all"], cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        problems.append("make -n all failed: " + r.stderr.strip()[:300])
    cmds = [c.strip() for c in r.stdout.splitlines() if c.strip()]
elif not shutil.which("make"):
    problems.append("make is not installed")

def stage_of(cmd):
    if "pairs_raw.parquet" in cmd and cmd.startswith("cp "):
        return "snapshot"
    for s in ["risk_v2.py run", "risk_v2.py merge"]:
        if s in cmd:
            return s
    for s in NEEDS:
        if s in ("snapshot", "risk_v2.py run", "risk_v2.py merge"):
            continue
        if s in cmd:
            return s
    if "cluster.py" in cmd:
        return "cluster.py"
    for s in ("headline.py", "slop.py"):
        if s in cmd:
            return s
    return None

stages = [stage_of(c) for c in cmds]
first = {}
for i, s in enumerate(stages):
    if s and s not in first:
        first[s] = i

if cmds:
    for s, deps in NEEDS.items():
        if s not in first:
            problems.append(f"{s}: not run by `make all`")
            continue
        for d in deps:
            if d in first and first[d] > first[s]:
                problems.append(f"{s}: runs before {d}, which writes its input")
            elif d not in first:
                problems.append(f"{d}: not run by `make all` (needed before {s})")
    if "refine_pairs.py" in first:
        later = [i for i, s in enumerate(stages) if s == "cluster.py" and i > first["refine_pairs.py"]]
        if later:
            problems.append("cluster.py runs after refine_pairs.py and would drop the `kind` column from pairs.parquet")
    # headline and slop must be recomputed after recluster
    if "recluster.py" in first:
        for s in ("headline.py", "slop.py"):
            if not any(x == s and i > first["recluster.py"] for i, x in enumerate(stages)):
                problems.append(f"{s}: not rerun after recluster.py")

if problems:
    print("check_build_order: FAIL")
    for p in dict.fromkeys(problems):
        print("  " + p)
    sys.exit(1)
print(f"check_build_order: OK ({len(cmds)} commands, every stage present and in order)")
