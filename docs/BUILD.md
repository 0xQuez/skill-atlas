# Building Skill Atlas from scratch

This is the ordered build. The `Makefile` at the repo root runs it; `docs/pipeline.md` keeps the
history and design notes.

## Setup

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt      # if requirements.txt is not in the repo yet, install the packages listed in docs/pipeline.md
```

The Makefile uses `.venv/bin/python` when it exists, otherwise `python3`.

## Full build

```bash
make all          # every stage below, in order
make -n all       # print the commands without running them
make check-order  # check that the stage order is still valid
```

`make <stage>` runs one stage and everything it depends on.

| # | `make` target | Command | Reads | Writes (`out/full/`) |
|---|---|---|---|---|
| 0 | `download` | Hugging Face `snapshot_download` of `mvaccargiu/gitskills` | | `hf/data/` |
| 1 | `ingest` | `ingest.py` | `hf/data/` | `atlas.duckdb`, `skills_meta_raw.parquet`, `ingest_stats.json` |
| 2 | `text` | `export_text.py` | `skills_meta_raw.parquet` | `text/part-*.parquet` |
| 3 | `minhash` | `minhash.py` | `text/` | `minhash_sig.npz` |
| 4 | `minhash-cluster` | `cluster.py` | `minhash_sig.npz` | `skills.parquet` (MinHash clusters, used to rank the embedding queue) |
| 5 | `embed-queue` | `prep_embed.py` | `skills.parquet` | `embed_queue.parquet` |
| 6 | `embed` | `embed.py` | `embed_queue.parquet` | `emb/shard_*.npz` (resumable) |
| 7 | `cluster-combined` | `cluster.py` | `minhash_sig.npz`, `emb/` | `pairs.parquet` (no `kind` column), `clusters.parquet`, `skills.parquet` |
| 8 | `combined-headline` | `headline.py` | clusters | `headline.json` |
| 9 | `combined-slop` | `slop.py` | `skills.parquet` | `skills.parquet` with `slop_skill`, `slop_criteria.json` |
| 10 | `snapshot-combined` | `cp` + pyarrow | `pairs.parquet`, `skills.parquet` | `pairs_raw.parquet`, `skills_combined_raw.parquet`, `_emb_only_pairs.parquet` |
| 11 | `body-embed` | `embed_body.py` | `_emb_only_pairs.parquet` | `body_emb.npz` |
| 12 | `body-lang` | `body_lang.py` | `_emb_only_pairs.parquet` | `body_lang.parquet` |
| 13 | `refine` | `refine_pairs.py` | `pairs_raw.parquet`, `skills_combined_raw.parquet`, body embeddings and language | `pairs.parquet` **with `kind`** |
| 14 | `recluster` | `recluster.py` | refined `pairs.parquet` | `skills.parquet`, `clusters.parquet`, `headline_clusters.json` |
| 15 | `headline` | `headline.py` | refined clusters | `headline.json` |
| 16 | `slop` | `slop.py` | refined `skills.parquet` | slop flags on refined clusters |
| 17 | `scores` | `score.py` | `text/` | `scores.parquet` (quality, risk v1) |
| 18 | `risk` | `risk_v2.py run`, `risk_v2b.py`, `risk_v2c.py` | `text/`, `scores.parquet` | `risk2/`, `risk2b.parquet`, `risk2c.parquet` |
| 19 | `risk-merge` | `risk_v2.py merge` | risk v2 passes | `scores.parquet` with risk v2, `risk_v2_stats.json` |
| 20 | `malicious` | `malicious_source.py` | refined `pairs.parquet`, `skills.parquet` | `malicious_source.parquet` |
| 21 | `verdict` | `verdict.py` (also runs `white_hat.py`) | skills, scores, malicious sources | `verdicts.parquet`, `verdicts_compact.parquet`, `white_hat.parquet` |
| 22 | `examples` | `emb_examples.py` | refined `pairs.parquet` | `emb_only_examples.json` |
| 23 | `search` | `server/build_search.py` | `verdicts_compact.parquet` | `search_api.parquet` |
| 24 | `dashboard` | `dashboard/build_data.py` | `out/full/*` | `dashboard/src/data/` |

Then build the site with `cd dashboard && npm ci && npm run build`.

## Why the order matters

- **`cluster.py` must not run after `refine_pairs.py`.** `cluster.py` rewrites `pairs.parquet` without
  the `kind` column. `recluster.py`, `malicious_source.py`, `verdict.py` (translation reasons) and
  `emb_examples.py` read `kind`. To fold in more embeddings, rerun from `cluster-combined` and let the
  refinement stages run again.
- **Stage 10 is a snapshot, not a script.** `refine_pairs.py` reads the raw combined pairs and the
  combined skills with slop flags, and `embed_body.py` and `body_lang.py` read the embedding-only pairs.
  No committed script wrote those copies, so the Makefile saves them right after the combined slop pass.
- **Scores can run any time after `text`.** They are placed after clustering here so the order is linear.

## What this replaces

`post_embed.sh` waited for a hardcoded embedding PID (`42701` by default) and then ran
`cluster.py`, `headline.py`, `slop.py`, `verdict.py`, `emb_examples.py` and `compare_headlines.py`.
It skipped the refinement stages (`embed_body.py`, `body_lang.py`, `refine_pairs.py`, `recluster.py`),
the scoring and risk stages, `malicious_source.py` and `server/build_search.py`, and its final
`cluster.py` run dropped `kind`. `compare_headlines.py` is an analysis step, not part of the build; run it
by hand if you need `headline_compare.json`.

## Checks

`python scripts/check_build_order.py` reads `make -n all` and fails if a stage is missing, runs before a
stage that writes its input, if `cluster.py` runs after `refine_pairs.py`, or if `post_embed.sh` is back.
