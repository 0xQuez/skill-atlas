# Utility eval: does a skill make the agent's work better?

The atlas's filters (dedupe, deny-list, mass-produced slop-skills) can say a skill is *safe and not junk*. They cannot say it is *useful*:
quality scores saturate above 80, and stars measure attention, not lift. This harness measures utility directly.
It runs the same agent on realistic tasks with and without a skill's SKILL.md, then has blind judges compare the outputs.

Results: [REPORT.md](REPORT.md). Machine-readable: `run/results.json` (everything) and `run/evidence.json`
(per skill, what the API and the tier rule consume).

## Pilot findings (December 2026)

Full tables: [REPORT.md](REPORT.md). 40 skills, 5 categories, 5 tasks each, 1,576 LLM calls.

1. **Three design skills are proven.** They beat no skill with confidence and also beat an off-topic skill head-to-head:
   [frontend-design](https://github.com/anthropics/claude-code/blob/HEAD/plugins/frontend-design/skills/frontend-design/SKILL.md)
   (0.90 [0.55, 0.99] vs no skill, 0.93 vs placebo),
   [web-design-guidelines](https://github.com/nexu-io/open-design/blob/HEAD/skills/web-design-guidelines/SKILL.md) (0.90, 0.65)
   and the long-tail [dsn-design-system](https://github.com/Matrixx0070/sudo-skills/blob/HEAD/docs/skills/dsn-design-system/SKILL.md)
   (0.95, 0.65), ranked 1.1M by the atlas. Screenshots: `run/shots/<task>/<skill_id>.jpg`.
2. **Most of the "lift" outside design is generic.** An off-topic skill (the placebo) beat no skill 0.55–0.90 of the time.
   Several skills that looked good against no skill, such as tdd-workflow (0.82) and debugging-executions (0.78),
   tie or lose to the placebo (0.50, 0.38). A long, structured system prompt helps on its own. The placebo arm is the
   control that keeps this from being reported as skill utility.
3. **Popularity and rank don't predict lift.** In design, the best skill was a long-tail pick. In copywriting,
   [copywriting](https://github.com/nexu-io/open-design/blob/HEAD/skills/copywriting/SKILL.md) (atlas rank 626) scored
   0.45 and brand-voice-consistency 0.25 [0.06, 0.61]. That's the closest thing to measured harm, but its interval still
   crosses 0.5.
4. **No skill is confidently harmful at n = 5,** and the noise floor (the same agent twice, no skill) ranged from 0.27 to
   0.75 across categories. Five tasks can show big wins but not small ones. Anything between about 0.3 and 0.7 is noise.
5. **The judges agree only fairly** (Cohen's kappa 0.31, raw agreement 60%). They picked the first-shown response 58% of
   the time, and 75% of verdicts survived an order swap. Running both orders cancels the position bias. Longer
   with-skill outputs score somewhat higher (r = 0.33), so part of the lift may be length.

## Pipeline

| step | file | what it does |
|---|---|---|
| tasks | `tasks.json` | 5 categories × 5 tasks, each with a rubric and an output format (design asks for one self-contained HTML page) |
| candidates | `select_candidates.py` | per category: non-ignored, canonical, non-slop skills whose *name* matches the category; deduped by name; top 5 by the atlas's current ranking plus 3 random long-tail picks (seeded). Fetches the live SKILL.md from GitHub and records whether it still matches the snapshot |
| generate | `harness.py --stage gen` | one output per (task, arm). Arms: `base`, `base2` (a second no-skill sample), one per candidate, and a placebo (the next category's top skill) |
| judge | `harness.py --stage judge` | every non-base arm vs `base`, by 2 judge models × both orders |
| aggregate | `report.py` | per-skill win rate, interval, status, controls, judge agreement, position bias, length bias, spend |
| render | `render.py` | design HTML → headless Chrome screenshot (`run/shots/<task>/<arm>.jpg`) |

```
python -m eval.utility.select_candidates      # needs out/full/{search_api,verdicts_compact}.parquet
python -m eval.utility.harness                # gen + judge; resumable; --mock for a free dry run
python -m eval.utility.report && python -m eval.utility.render
```

Config lives in `config.json`: models, token limits, concurrency, a hard **budget** (max calls and tokens; the run
stops cleanly when the next call would cross it), candidate counts, the interval level and the proven bar. The API key
is read from the env var named in `api_key_env`; it is never written to disk or logs.

## Design choices and trade-offs

- **The task is the unit of evidence, not the judgment.** Four judgments on one task (2 judges × 2 orders) see the same two
  outputs, so they are correlated. They are averaged into one score per task in [0, 1]. Counting them separately would
  quadruple n and fake certainty.
- **Jeffreys Beta interval, 90%, bar 0.5.** Per-task scores are fractional successes. With 5 tasks a skill needs about 4.5/5
  to be called proven. That is strict on purpose: the cost of a false "proven" (an agent trusts a useless skill) is higher
  than a false "no lift" (a good skill waits for more tasks). The pilot can only detect big effects. More tasks per
  category is the lever, and it is a config change.
- **Both orders, always.** LLM judges prefer one position. Running A/B and B/A makes a position-only judge score 0.5 by
  construction, and `position_consistency` reports how often it happened.
- **Two judges from other model families.** The generator is DeepSeek; the judges are Qwen and GLM, so neither judge
  grades its own family's writing. Generator self-preference would cancel anyway (both arms share a generator).
  Cohen's kappa between judges is reported, so a low-agreement category can be discounted.
- **Controls.** `base2` vs `base` is the noise floor: it should land near 0.5, and anything a skill does inside that band
  is noise. The placebo (a strong skill from another category) tests whether *any* long system prompt helps, which
  would mean the lift is not about the skill's content.
- **Proven has to beat the placebo, not just no skill.** Stage 2 (`--stage vs-placebo`) puts the top 3 skills per
  category head-to-head against the off-topic skill. A skill stays proven only if it wins at least half of that
  matchup. That costs 300 extra calls, and it is what separates "this skill's content helps" from "a long prompt helps".
- **Length bias is measured, not just warned about.** The judge prompt says not to reward length. The report also
  correlates the with/without length ratio with the task score.
- **Judges see text, even for design.** Judges read the HTML, not the rendered page. That is cheaper and works with
  any judge model, but misses purely visual quality. See "Design is judged by people" below for why there is no screenshot judge.
- **Reasoning off for the agent.** The agent model reasons by default and spent its whole token budget thinking on long
  pages, returning nothing. Both arms run with reasoning off, so the comparison stays fair.
- **Idempotent and content-addressed.** Every output is a file keyed by category/task/arm (and judge/order). A rerun skips
  what exists, so a crash or budget stop resumes where it left off and never pays twice. Writes are atomic.
- **Candidates include off-target skills on purpose.** A name match like "design-system" may be about Figma tokens, not
  UI. That's how the current ranking behaves, and measuring it is the point.

## Decisions

- **Small on purpose, strict bar.** The pilot is deliberately small: 5 tasks per category, one agent model, one sample per arm. The `proven` bar stays strict: the whole 90% interval above 0.5 (about 4.5 of 5 tasks), plus winning at least half of the head-to-head against the off-topic skill. With 5 tasks only large effects can be proven, and that is accepted. The data is enough to start a review conversation. **A bigger run is future work**, held until the budget allows it. No additional inference was run to recompute the results after the pilot.
- **Measured harm is tier `slop`.** A skill whose whole 90% interval vs no skill is below 0.5 gets the tier `slop`: *measured, makes an agent's work worse*. The eval status stays `hurts`; the tier rule in `server/tiers.py` maps it. This is not the mass-produced **slop-skill** tag, which is a filter and sends skills to `ignore`. No pilot skill landed in `slop`: the lowest was brand-voice-consistency at 0.25 [0.06, 0.61].
- **Design is judged by people. No vision or screenshot judge.** Design quality is subjective taste, so the saved screenshots (`run/shots/`) are there for people to judge for themselves. An automated judge of design taste isn't the right tool. Judges compare the HTML text. **Future work, an open research question:** a judge fine-tuned on one user's or a group's design preferences, a personal-taste model.

## Help scale this

The pilot is deliberately small: 5 tasks per category, one sample per arm. The most valuable next result is the same
eval at 50 to 100 tasks per category with strong judges. Instructions, the config fields and cost guidance are in
[`CONTRIBUTING.md`](../../CONTRIBUTING.md).

## Limits

- 5 tasks per category, one agent model, one sample per arm: a pilot. `no_lift` means "not shown," not "useless."
- A skill can be great at tasks we did not write. The tasks are realistic but few.
- Skills are injected as a system-prompt block (truncated at `skill_max_chars`). Agents that load skills on demand,
  with scripts and reference files, may get more out of them.
