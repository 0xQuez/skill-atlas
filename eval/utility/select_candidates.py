"""Pick candidate skills per category from the atlas and fetch their SKILL.md text.

Selection (per category, from out/full/search_api.parquet):
  pool      = verdict 'use' (no filter fired), canonical, not slop, not white-hat, quality >= min_quality,
              and the category pattern matches the skill's NAME (and its name+description). A description-only match
              pulled in slide-deck and video templates that merely mention "marketing" or "statistics".
  dedupe    = one skill per normalised name (name_key), so ten forks of "frontend-design" count once
  top_n     = the first N by the atlas's current ranking (rk: what the API would show first)
  long_tail = long_tail_n drawn at random (seeded) from the pool *beyond* the first long_tail_skip_top, so the eval
              is not only measuring popular skills
Skills whose GitHub link is dead fall through to the next candidate; dead links are recorded, not hidden.
Writes <out_dir>/candidates.json and <out_dir>/skills/<skill_id>.md.
Usage: python -m eval.utility.select_candidates [config.json]"""
from __future__ import annotations
import hashlib, json, os, random, sys, urllib.error, urllib.request
import duckdb

HERE = os.path.dirname(os.path.abspath(__file__))


def raw_url(github_url: str) -> str:
    # https://github.com/o/r/blob/HEAD/path -> https://raw.githubusercontent.com/o/r/HEAD/path
    return github_url.replace("https://github.com/", "https://raw.githubusercontent.com/", 1).replace("/blob/", "/", 1)


def git_blob_sha(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def fetch(url: str) -> bytes | None:
    try:
        return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "skill-atlas-eval"}), timeout=30).read()
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError):
        return None


def pool(con, pattern: str, min_quality: int):
    return con.execute("""
      SELECT skill_id, name, name_key, description, github_url, rep_repo, rep_path, top_repo, v.file_sha, max_stars, quality, rk
      FROM sidx LEFT JOIN (SELECT skill_id, file_sha FROM vc) v USING (skill_id)
      WHERE verdict = 'use' AND is_canonical AND NOT slop_skill AND NOT coalesce(white_hat, false) AND quality >= ?
        AND regexp_matches(lower(coalesce(name,'') || ' ' || coalesce(description,'')), ?)
        AND regexp_matches(lower(replace(replace(coalesce(name,''), '-', ' '), '_', ' ')), ?)
      ORDER BY rk""", [min_quality, pattern, pattern]).fetchall()


def main(cfg_path=os.path.join(HERE, "config.json")):
    cfg = json.load(open(cfg_path)); C = cfg["candidates"]
    tasks = json.load(open(os.path.join(HERE, "tasks.json")))["categories"]
    out = cfg["out_dir"]; os.makedirs(os.path.join(out, "skills"), exist_ok=True)
    con = duckdb.connect(); con.execute("SET memory_limit='2GB'")
    con.execute(f"CREATE VIEW sidx AS SELECT * FROM read_parquet('{os.environ.get('SKILL_ATLAS_SEARCH', 'out/full/search_api.parquet')}')")
    con.execute(f"CREATE VIEW vc AS SELECT * FROM read_parquet('{os.environ.get('SKILL_ATLAS_DATA', 'out/full/verdicts_compact.parquet')}')")
    cols = ["skill_id", "name", "name_key", "description", "github_url", "rep_repo", "rep_path", "top_repo", "file_sha", "max_stars", "quality", "rk"]
    result = {"selection": C, "categories": {}}
    for cat, spec in tasks.items():
        rows = [dict(zip(cols, r)) for r in pool(con, spec["match"], C["min_quality"])]
        seen, uniq = set(), []
        for r in rows:
            k = r["name_key"] or f"id:{r['skill_id']}"
            if k not in seen:
                seen.add(k); uniq.append(r)
        rng = random.Random(f"{C['seed']}:{cat}")
        tail_pool = uniq[C["long_tail_skip_top"]:]
        rng.shuffle(tail_pool)
        picked, dead = [], []

        def take(src, n, stratum):
            got = 0
            for r in src:
                if got >= n:
                    break
                if any(p["skill_id"] == r["skill_id"] for p in picked):
                    continue
                path = os.path.join(out, "skills", f"{r['skill_id']}.md")
                data = open(path, "rb").read() if os.path.exists(path) else None
                url = raw_url(r["github_url"])
                if data is None:
                    data = fetch(url)
                    if data is None and r["rep_repo"] and r["rep_path"]:
                        url = f"https://raw.githubusercontent.com/{r['rep_repo']}/HEAD/{r['rep_path']}"
                        data = fetch(url)
                    if data is None:
                        dead.append({"skill_id": r["skill_id"], "name": r["name"], "github_url": r["github_url"]})
                        continue
                    open(path, "wb").write(data)
                picked.append({**{k: r[k] for k in cols if k != "rep_path"}, "stratum": stratum, "fetched_from": url,
                               "fetched_blob_sha": git_blob_sha(data), "content_matches_snapshot": git_blob_sha(data) == r["file_sha"],
                               "chars": len(data.decode("utf-8", "replace"))})
                got += 1

        take(uniq, C["top_n"], "top")
        take(tail_pool, C["long_tail_n"], "long_tail")
        result["categories"][cat] = {"pool_size": len(rows), "pool_unique_names": len(uniq), "picked": picked, "dead_links": dead}
        print(cat, "pool", len(rows), "unique", len(uniq), "picked", [(p["skill_id"], p["name"], p["stratum"]) for p in picked], "dead", len(dead), flush=True)
    json.dump(result, open(os.path.join(out, "candidates.json"), "w"), indent=1, default=str)


if __name__ == "__main__":
    main(*sys.argv[1:])
