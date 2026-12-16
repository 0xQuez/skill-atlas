# Skill Atlas build. `make all` runs every stage in order, from the GitSkills download to the
# dashboard data. Each stage writes into out/full/, and `make <stage>` runs one stage.
# Order and inputs: docs/BUILD.md. Python comes from .venv when it exists.

PY := $(shell test -x .venv/bin/python && echo .venv/bin/python || echo python3)
F  := out/full

.PHONY: all download ingest text minhash-cluster embed-queue embed minhash cluster cluster-combined combined-headline combined-slop \
        snapshot-combined body-embed body-lang refine recluster headline slop scores risk risk-merge \
        malicious verdict examples search dashboard check-order clean-help

all: dashboard

# 0. data
download:
	$(PY) -c "from huggingface_hub import snapshot_download as s; s('mvaccargiu/gitskills', repo_type='dataset', local_dir='hf', allow_patterns=['data/artifacts/*','data/repos/*','data/mining_runs/*','README.md','scripts/*'], max_workers=8)"

# 1. ingest and text
ingest: ingest.py
	$(PY) ingest.py

text: export_text.py
	$(PY) -u export_text.py

# 2. embeddings and MinHash
embed-queue: prep_embed.py
	$(PY) prep_embed.py

embed: embed.py
	$(PY) -u embed.py

minhash: minhash.py
	$(PY) -u minhash.py

# 3. clustering. First pass may be MinHash-only; run again after embed to fold in embeddings.
#    Writes pairs.parquet WITHOUT the `kind` column.
cluster: cluster.py
	$(PY) -u cluster.py

cluster-combined: cluster.py
	$(PY) -u cluster.py

combined-headline: headline.py
	$(PY) headline.py

combined-slop: slop.py
	$(PY) slop.py

# 4. keep the raw combined pairs and skills that refine_pairs.py reads, and pick out the
#    embedding-only pairs (no MinHash pair) that embed_body.py and body_lang.py read.
snapshot-combined:
	cp $(F)/pairs.parquet $(F)/pairs_raw.parquet
	cp $(F)/skills.parquet $(F)/skills_combined_raw.parquet
	$(PY) -c "import pyarrow.parquet as pq; p = pq.read_table('$(F)/pairs_raw.parquet'); pq.write_table(p.filter(p.column('jaccard').is_null()), '$(F)/_emb_only_pairs.parquet'); print('embedding-only pairs:', p.column('jaccard').is_null().to_pylist().count(True))"

# 5. v4 refinement of embedding-only pairs
body-embed: embed_body.py
	$(PY) -u embed_body.py

body-lang: body_lang.py
	$(PY) body_lang.py

refine: refine_pairs.py
	$(PY) -u refine_pairs.py

recluster: recluster.py
	$(PY) -u recluster.py

# 6. headlines and slop on the refined clusters
headline: headline.py
	$(PY) headline.py

slop: slop.py
	$(PY) slop.py

# 7. quality and risk (v1 scores, then risk v2 passes a, b, c, then merge)
scores: score.py
	$(PY) -u score.py

risk: risk_v2.py risk_v2b.py risk_v2c.py
	$(PY) -u risk_v2.py run
	$(PY) -u risk_v2b.py
	$(PY) -u risk_v2c.py

risk-merge: risk_v2.py
	$(PY) risk_v2.py merge

# 8. known harmful collections, verdicts (verdict.py also runs white_hat.py), examples
malicious: malicious_source.py
	$(PY) -u malicious_source.py

verdict: verdict.py
	$(PY) -u verdict.py

examples: emb_examples.py
	$(PY) emb_examples.py

# 9. search index for the API, dashboard data
search: server/build_search.py
	$(PY) server/build_search.py

dashboard: dashboard/build_data.py
	cd dashboard && ../$(PY) build_data.py

# Full build order. Each stage depends on the one before it, so `make all` runs them in this order.
ingest: download
text: ingest
minhash: text
minhash-cluster: minhash
embed-queue: minhash-cluster
embed: embed-queue
cluster-combined: embed
combined-headline: cluster-combined
combined-slop: combined-headline
snapshot-combined: combined-slop
body-embed: snapshot-combined
body-lang: body-embed
refine: body-lang
recluster: refine
headline: recluster
slop: headline
scores: slop
risk: scores
risk-merge: risk
malicious: risk-merge
verdict: malicious
examples: verdict
search: examples
dashboard: search

# Static check of the stage order (scripts/check_build_order.py)
check-order:
	$(PY) scripts/check_build_order.py

minhash-cluster: cluster.py
	$(PY) -u cluster.py
