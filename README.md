# Skill Atlas

Skill Atlas helps an AI agent choose which skills (`SKILL.md` files) to use. It covers about 1.9 million public skills from GitHub: the [GitSkills](https://huggingface.co/datasets/mvaccargiu/gitskills) dataset ([Destefanis et al., arXiv 2608.10906](https://arxiv.org/abs/2608.10906), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).

**The question:** can an agent tell which skills are useful, which are slop, and which to ignore, cheaply enough to do it before every install? Popularity isn't utility. A skill is useful if an agent does measurably better work **with** it than **without** it. See [`docs/MISSION.md`](docs/MISSION.md).

![Overview of the Skill Atlas dashboard](dashboard/screenshots/overview.png)

## Results so far

60 realistic agent tasks, 5 picks each. Blind relevance judgments cover 24 of those tasks, top 3 picks per method. Numbers are from [`eval/results.json`](eval/results.json). The ranges are 95% bootstrap intervals over tasks.

- **The atlas search API picks good skills more often.** "Good" means the skill directly serves the task and is reusable. The shipped API (`/skills/search?verdict=use`) picked a good skill **61.1%** of the time. Plain BM25 search over the same deduplicated skills managed **40.3%**: **+20.8 points [+4.2, +36.1]**. Its picks also fit the task more often (98.6% vs 93.1%).
- **Far fewer duplicate picks.** In an agent's top 5, near-duplicates dropped from **7.3% to 1.0%** against BM25 over distinct skills (−6.3 points [−9.0, −4.0]). Against file-level search, where every copy counts as a separate hit (like GitHub code search), they dropped from 26.3% to 1.0%.
- **More real choices.** 4.95 distinct skills in the top 5, against 4.63 for deduplicated BM25 and 3.68 for file-level search.
- **The filter alone doesn't cost relevance, and doesn't buy it.** Applying the atlas filter to BM25's own candidates didn't change judged relevance (94.4% vs 93.1%) or good picks (+5.6 points [−2.8, +13.9]). The API's gain comes from its own matching and ranking rules (all words must match; names first; originals before copies; then reach), not from filtering alone.

The caveats matter. There is one AI judge, not people, and 24 judged tasks give wide intervals. Popularity is part of the API's ranking, and popularity isn't utility. That is why the next step is a **with-vs-without utility eval**: run an agent on real tasks with and without each candidate skill, judge the outputs blind, and only call a skill `proven` when it wins. The full write-up is in [`eval/README.md`](eval/README.md).

### Utility pilot: with vs without the skill

The atlas now measures utility directly ([eval/utility](eval/utility/README.md)). It runs the same agent on realistic
tasks with and without a skill, and blind judges compare the outputs in both orders. Every skill also has to beat
an off-topic skill. On a 40-skill pilot, three design skills were **proven**: frontend-design, web-design-guidelines
and a long-tail dsn-design-system that the atlas ranked 1.1M. Outside design, most of the apparent lift came from
having *any* long system prompt; the off-topic placebo won 55–90% of the time. Leaderboards and screenshots:
[eval/utility/REPORT.md](eval/utility/REPORT.md).

**What the pilot cost.** The task agent was DeepSeek V4.1 Flash (`deepseek/deepseek-v4.1-flash-1017`). Two judge models,
Qwen4 Max and GLM-5.4, compared the outputs, all through Nous Portal's OpenAI-compatible API. The 40-skill pilot used
**1,576 calls, 11.1M tokens, and about $17.00** at the provider's reported prices (from
[`eval/utility/run/ledger.jsonl`](eval/utility/run/ledger.jsonl)):

| Role | Model | Calls | Prompt tokens | Completion tokens | Cost |
|---|---|---:|---:|---:|---:|
| Task agent | `deepseek/deepseek-v4.1-flash-1017` | 275 | 0.45M | 0.90M | $0.50 |
| Judge | `qwen/qwen4-max` | 651 | 4.56M | 1.03M | $10.33 |
| Judge | `z-ai/glm-5.4` | 650 | 4.10M | 0.10M | $6.16 |
| **Total** | | **1,576** | **9.11M** | **2.03M** | **$17.00** |

Doing the work is cheap. Judging it costs about 33 times as much, because every judgment reads both full outputs, in
both orders, with two judges. That's why measured utility can't run on all 1.9M skills. The atlas filters
cheaply first, and pays for with-vs-without evidence only on the shortlist an agent will actually choose from. Halving
judge cost (one strong judge, or a cheaper second judge) is the main lever for scaling to more categories.

### This is a pilot. Help scale it

The utility results above come from **5 tasks per category**, which is enough to start a conversation and too few
to settle much. Only large effects show up, which is why just three skills are `proven` and none is confirmed `slop`.
The next step is **50 to 100 tasks per category, judged by frontier-class models**. If you have cheaper access to
strong models, fork the repo and run it. The harness takes any OpenAI-compatible endpoint, has hard budget caps,
and resumes where it stopped. See [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Tiers

Each skill gets a **tier**. The tier says what an agent should do with it:

| Tier | Meaning |
|---|---|
| `proven` | Beat the same agent without the skill in the blind with-vs-without eval. |
| `promising` | Passes every filter, is the original of its copy family, quality score ≥ 80. Not evaluated yet. |
| `unproven` | Passes the filters, but nothing says it helps (or the eval found no lift). |
| `caution` | A risk or quality flag fired. Risk flags only. |
| `slop` | **Measured:** in the with-vs-without eval, the agent's output with this skill was worse than without it. |
| `ignore` | Junk, a near-copy (follow `canonical_id`), a slop-skill, high risk, or from a known harmful collection. |

Tier `slop` is not the **slop-skill** tag below. A slop-skill is mass-produced, which is a filter, and it goes to `ignore`. Tier `slop` means measured harm.

Snapshot counts: promising 993,908 · unproven 169,472 · caution 139,907 · ignore 574,694. Proven 0 and slop 0 before the utility eval. The `promising` list is large on purpose. Structural quality signals saturate: skills above 80 were judged usable about 70–78% of the time, with no gain from 80 to 100. They can screen out thin files, but they can't rank good ones. Measured lift can, and that is what fills `proven`.

The older `verdict` (`use` / `caution` / `ignore`) is still returned unchanged, for compatibility. `use` only means "no filter fired". The rule is in [`server/tiers.py`](server/tiers.py).

- A **near-copy** is a skill whose text is almost the same as another skill's.
- A **slop-skill** is one of many mass-produced, near-empty skills from one account. Slop-skills stay searchable. They are tagged, not hidden.
- **White-hat** skills are legitimate security tools (pentest, CTF, forensics, or malware analysis). They do dangerous things on purpose. Use them only for security work you're allowed to do. The tag never changes the verdict.

## Try it

| What | Local | Hosted |
|---|---|---|
| Website | http://127.0.0.1:8770 | https://huggingface.co/spaces/0xQuez/skill-atlas-web (direct: https://0xquez-skill-atlas-web.static.hf.space) |
| Search API and MCP tools | http://127.0.0.1:8765 (`/skills/search`, `/mcp`) | https://0xquez-skill-atlas-api.hf.space (`/skills/search`, `/mcp`) |
| Dataset (Parquet + cards) | `out/full/` after you build it | https://huggingface.co/datasets/0xQuez/skill-atlas |

### Website

```bash
cd dashboard
npm install
npm run data     # needs out/full/ from the pipeline, or copy the published Parquet files
npm run build
npm run serve    # http://127.0.0.1:8770 — use http-server, not python -m http.server (Range requests required)
```

### API and MCP

```bash
# from the repo root, with out/full/verdicts_compact.parquet and out/full/search_api.parquet in place
cd server && DUCKDB_MEMORY=1GB ../.venv/bin/uvicorn app:app --host 127.0.0.1 --port 8765
# in another terminal:
.venv/bin/python server/test_mcp.py http://127.0.0.1:8765/mcp
```

Every word in a search must appear, in any order, in the skill's name, owner/repo, or the start of its description. Results prefer an exact owner/repo match, then all words in the name, then **use** before **caution** before **ignore**, then originals, then more stars. Add `tier=proven|promising|unproven|caution|ignore` to filter by tier. The website uses the same rules.

**HTTP API**

| Method | Path | Notes |
|---|---|---|
| GET | `/skills/search?q=&tier=&verdict=&slop=&white_hat=&limit=` | `tier` is `proven`, `promising`, `unproven`, `caution`, `slop` or `ignore` (`slop` = measured worse, not the `slop=` mass-produced filter); `verdict` is `use`, `caution` or `ignore`; `white_hat` is `include` (default), `exclude` or `only`; `limit` max 100 |
| GET | `/skills/{skill_id}/verdict` | one skill, with `tier`, `tier_reasons`, `verdict` and `reasons` |
| GET | `/skills/{skill_id}/canonical` | the original version, or a note that no safe original exists |
| GET | `/skills/lookup?url=` or `?sha=` | find a skill by GitHub URL (blob, tree, raw, skill folder, or `owner/repo`) or by the git blob sha of its SKILL.md; returns tier plus the evidence behind it and links to sample outputs |
| GET | `/leaderboards?category=&limit=` | per-category ranking by measured lift (only evaluated skills) |
| GET | `/stats` | headline numbers |
| GET | `/healthz` | `{"ok": true}` |

```bash
curl -s "http://127.0.0.1:8765/skills/search?q=terraform+module&verdict=use&limit=3"
```

**MCP tools** (streamable HTTP at `/mcp`): `search_skills`, `get_skill_verdict`, `find_canonical`, `lookup_skill`, `top_skills`. Same filters as the HTTP API.

```json
{
  "mcpServers": {
    "skill-atlas": { "url": "https://0xquez-skill-atlas-api.hf.space/mcp" }
  }
}
```

Point an MCP client at that URL, or at `http://127.0.0.1:8765/mcp` when you run the API locally. The hosted API is a Hugging Face Space and may go to sleep after idle time; the first request after that can take a minute to wake it. It is rate-limited to 60 requests per minute per IP (`/healthz` and `/` are not limited).

## Verdict (filter label), slop-skills, and white-hat tags

| Verdict | Meaning |
|---|---|
| **use** | No filter fired. This is not an endorsement; see the tier. |
| **caution** | Read the reasons first (medium risk or rough quality). |
| **ignore** | A copy, slop-skill, junk, or danger. Don't install this one. If it's a copy, follow `canonical_id` to the original. |

Slop-skills are included in search and marked, never hidden. Stats are shown with and without them.

White-hat skills (13,981 of them, in about 1,900 repos) get a `white_hat` flag, a `white_hat_kind` of `offensive` or `forensics`, and `category: "white_hat_security"`. In a hand check of 40 tagged skills, 36 were real security tools, 2 were wrong and 2 were unclear. Filter them with `white_hat=include|exclude|only`.

Skills from known harmful collections (security benchmarks that ship booby-trapped skills, and close copies of the harmful part) are marked **ignore** with the reason `known_malicious_source`. They are never chosen as the original. Real security toolkits, including AeonDave/malskill, are not on that list; they are tagged white-hat instead.

![Search results with a white-hat badge](dashboard/screenshots/search-whitehat.png)

## Data, attribution, and license

- **Code** in this repository is [MIT](LICENSE).
- **The skill snapshot** is [GitSkills](https://huggingface.co/datasets/mvaccargiu/gitskills) by Destefanis, Graziotin, Vaccargiu and Ortu, [arXiv 2608.10906](https://arxiv.org/abs/2608.10906), shared under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Please credit them if you use this project or the derived files.
- **Derived data** (verdicts, clusters, scores, search indexes) is also CC BY 4.0, as a work based on GitSkills. The same attribution applies.
- **Skill contents** remain under each file's own license. Many GitHub repos declare none. This project links out to GitHub rather than re-hosting full skill bodies.

## How to reproduce

The full ordered build (pipeline → verdicts → search index → eval → dashboard) is documented in [`docs/BUILD.md`](docs/BUILD.md). The short path, if you only want the site or API, is the published Parquet files at https://huggingface.co/datasets/0xQuez/skill-atlas. The build history and design notes are in [`docs/pipeline.md`](docs/pipeline.md).

### What the atlas does not do yet

- It can't tell when a skill only works in one project. That was the most common problem in the blind check.
- Its quality signals can't rank good skills against each other (they saturate above 80). Only the with-vs-without eval can, and it covers a small pilot so far.
- Risk flags outside known harmful collections are rough. Of 370 skills newly marked high-risk, 289 were in those collections. In a hand review of 30 of the other 81, only 3 really sent secrets or keys to an unvetted host; the rest were mostly offensive-security notes, a hard-coded server IP, or a pattern mistake.

## What's in this repo

- `dashboard/` — the website (Overview, Search, Copies, Slop-skills, Security tools, Eval, For agents, About).
- `server/` — the JSON API and MCP tools.
- `eval/` — the 60-task test and the write-up of the results.
- `hf_publish/` — cards, a Docker Space, a static Space and `publish.sh` for Hugging Face. Nothing is uploaded until you run that script with a token.
- Root `*.py` — the pipeline that builds `out/full/`.
- `docs/pipeline.md` — the technical build log.

## Citation

Please cite GitSkills, and this project if you use the verdicts or the eval:

    Destefanis et al., GitSkills, arXiv 2608.10906.
    Skill Atlas, https://github.com/0xQuez/skill-atlas
