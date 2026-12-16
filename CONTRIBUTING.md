# Contributing: help scale the utility eval

Skill Atlas asks whether a skill makes an agent's work **measurably better**. So far that has only been tested in a
**pilot**: 5 tasks per category across 5 categories (design, software engineering, marketing, copywriting, data
analysis), 40 candidate skills, and two judge models. It cost about $17 in inference (see the README).

Five tasks per category is far too few. A run of the same agent twice with no skill scored anywhere from 0.27 to 0.75
against itself, so the pilot can only detect large effects. That's why only three design skills clear the `proven` bar
and no skill is confirmed as `slop`. **We'd love results from 50 to 100 tasks per category, judged by strong
(frontier-class) models.** If you have cheaper access to capable models, this is the most useful contribution you can make.

## How to run a bigger eval

1. Fork the repo and install the requirements.
2. Add tasks to `eval/utility/tasks.json`, following the existing entries for each category. Good tasks are realistic,
   self-contained, and have a clear deliverable that a judge can compare. New categories are welcome.
3. Copy `eval/utility/config.json` and set:
   - `api_base` / `api_key_env`: any OpenAI-compatible endpoint. The key is read from that env var and never written to disk.
   - `agent_model` and `judge_models`: use judges from a different model family than the agent, and ideally two of them.
   - `budget.max_calls` / `budget.max_total_tokens`: hard caps. The run stops when it hits them.
   - `candidates`: how many top-ranked and long-tail skills to test per category.
4. Dry-run for free, then run for real. Everything is cached, so an interrupted run resumes where it stopped:
   ```
   python -m eval.utility.select_candidates
   python -m eval.utility.harness my_config.json --mock
   python -m eval.utility.harness my_config.json
   python -m eval.utility.harness my_config.json --stage vs-placebo
   python -m eval.utility.report && python -m eval.utility.render
   ```
5. Open a PR with your config, tasks, `results.json`, `evidence.json` and the call/token ledger. Report the models, the
   number of tasks, and the cost.

## Rough cost

In the pilot, generating outputs was cheap (DeepSeek V4.1 Flash: 275 calls, $0.50). Judging was about 33 times
more expensive, because every judgment reads both outputs, in both orders, with two judges. Cost grows roughly
linearly with tasks × candidates × judges, so judge price is the main factor. A cheaper judge that still agrees well
with a frontier judge on a sample would make large runs affordable.

## Ground rules

- Keep the `proven` bar strict: the 90% interval vs no skill must be above 0.5, and the skill must beat the off-topic
  placebo. Change it only in a separate, argued PR.
- Don't commit third-party `SKILL.md` contents (`select_candidates` re-fetches them).
- Design taste is subjective. Screenshots are for people to judge. A screenshot judge or a taste model trained on
  specific users' preferences is an open research question, not a drop-in.
