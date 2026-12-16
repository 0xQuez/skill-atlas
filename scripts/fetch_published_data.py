#!/usr/bin/env python3
"""Download the published Skill Atlas Parquet files from Hugging Face for CI and local smoke tests.

The pipeline outputs in out/full/ are not in git. The published dataset has the files the API,
the MCP server and the dashboard read, so a fresh clone can run them without rebuilding.

Writes:
  out/full/verdicts_compact.parquet, out/full/search_api.parquet, out/full/headline.json
  dashboard/src/data/search_index.parquet, dashboard/src/data/skill_details.parquet
Files that already exist are kept. Uses only the standard library.
"""
import os, shutil, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.environ.get("SKILL_ATLAS_DATASET_URL", "https://huggingface.co/datasets/0xQuez/skill-atlas/resolve/main")
FILES = {
    "verdicts_compact.parquet": "out/full/verdicts_compact.parquet",
    "search_api.parquet": "out/full/search_api.parquet",
    "headline.json": "out/full/headline.json",
    "search_index.parquet": "dashboard/src/data/search_index.parquet",
    "skill_details.parquet": "dashboard/src/data/skill_details.parquet",
}

for name, rel in FILES.items():
    dest = os.path.join(ROOT, rel)
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        print(f"have {rel}")
        continue
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".part"
    print(f"download {name} -> {rel}", flush=True)
    with urllib.request.urlopen(f"{BASE}/{name}", timeout=300) as r, open(tmp, "wb") as f:
        shutil.copyfileobj(r, f)
    os.replace(tmp, dest)
print("published data ready")
