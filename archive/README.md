# Archive

Sample-stage prototypes from the first day of the project (Nov 9, 2026). They ran on the
13,000-skill GitSkills sample (`data/agent_skills_sample.db`) and are kept for history only.
The full-scale pipeline does not use them.

| File | What it did | Replaced by |
|---|---|---|
| `profile_sample.py` | Profiled the sample: lengths, languages, copies, top names and owners | `ingest.py`, `headline.py` |
| `neardup.py` | Near-duplicate prototype: MinHash Jaccard plus MiniLM cosine on the sample | `minhash.py`, `cluster.py`, `refine_pairs.py` |
| `risk.py` | Quality and risk heuristic v0 on the sample | `score.py`, then `risk_v2*.py` |

They expect to run from the repo root (`python archive/profile_sample.py`) and write to `out/`.
