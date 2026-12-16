# Mission

**Can an agent tell which skills are useful, which are slop, and which to ignore, and do it cheaply enough to run before every install?**

The test case is a real request: *"find me the best design skills."* Stars and download counts say what is popular. They don't say whether an agent does better work with the skill than without it. Skill Atlas tries to answer that second question, across the common skill categories: design and frontend, software engineering, marketing, copywriting, data analysis and more.

## What counts as evidence of utility

From strongest to weakest:

1. **Measured lift.** The same agent, the same task, run twice: without the skill, and with the `SKILL.md` loaded as instructions. A blind judge compares the two outputs. The order is randomized, the judge sees both orderings, and a second judge model checks the first. A skill has utility when it wins this comparison across several realistic tasks in its category, with a confidence interval that clears a bar. This is the only signal that can make a skill `proven`.
2. **Artifacts.** What was actually made with the skill: the HTML page, the code, the landing-page copy, saved next to the no-skill version of the same task. People can judge them for themselves, and so can we.
3. **Quality signals.** Structural checks on the file: valid front matter, a clear description of when to use it, real instructions, reasonable length. They separate thin files from real ones, but they saturate. In the blind check, skills scoring 60–79 were usable 34% of the time and skills at 80 or more about 70–78%, with no gain above 80 (`eval/judged_picks.csv`). Quality signals can make a skill `promising`, never `proven`.
4. **Filters.** Exact and near copies, mass-produced slop, junk, risky code, known harmful collections. These are good at saying what to *skip*. They say nothing about what is good.

**Not evidence of utility:** stars, forks, download counts, how many repos copied a file, how recent it is. They are useful for finding candidates to test, and the eval samples beyond them on purpose (see `eval/utility/`), but they never set a tier.

## Tiers

Every skill gets one tier. The rule lives in [`server/tiers.py`](../server/tiers.py) and is tested in `tests/test_tiers.py`.

| Tier | Meaning | What an agent should do |
|---|---|---|
| `proven` | Beat the no-skill baseline in the with-vs-without eval for its category. The lower end of the win-rate interval is above the bar. | Prefer it. |
| `promising` | Passes every filter, is the original of its copy family, quality score 80 or more. Not evaluated yet. | A good shortlist. Read it before relying on it. |
| `unproven` | Passes every filter, but nothing says it helps: either not evaluated and weaker quality signals, or evaluated with no measurable lift. | Use only if nothing better exists. |
| `caution` | A risk or quality flag fired. Risk flags only; no measurement is involved. | Read the reasons first. |
| `slop` | **Measured:** the eval found the agent's output with this skill **worse** than without it. The whole win-rate interval is below 0.5. | Don't use it. |
| `ignore` | Junk, a copy (follow `canonical_id`), a slop-skill, high risk, or from a known harmful collection. | Don't install it. |

Two rules sit on top:

- **Safety outranks utility.** A skill that wins the eval but trips a risk flag stays `caution`.
- **Two different "slops".** A **slop-skill** is a static tag for mass-produced, near-empty skills from one account. Those go to `ignore`, unchanged. The **tier `slop`** always means one thing: *measured, makes an agent's work worse*. Mass-produced skills are not put in tier `slop`, because that would claim a measurement nobody ran. A filter can say a skill is thin; only the eval can say it makes work worse.
- **A measured loss outranks a risk flag.** A flagged skill that lost the eval is `slop`, not `caution`.
- **Tested and flat is not promising.** A polished skill that showed no lift drops to `unproven`. Looking good on paper doesn't outrank a measurement.

The older `verdict` field (`use` / `caution` / `ignore`) is still returned for compatibility. It only says whether a filter fired. `use` maps to `proven`, `promising` or `unproven`.

## How strict, and how big

The utility pilot is **deliberately small**: 5 categories, 5 tasks each, 8 candidate skills per category. The `proven` bar stays **strict**: the whole 90% interval has to be above 0.5, which takes about 4.5 wins out of 5, and the skill also has to win at least half of a head-to-head against an off-topic skill. With so few tasks, only large effects can be proven, and that is the intended trade-off. A false `proven` sends agents to a skill that doesn't help. A false `no_lift` only leaves a good skill waiting. The pilot is enough to start the conversation. **A bigger run (more tasks per category, more samples per arm) is future work**, held until the budget allows it.

## Design is judged by people

Design quality is subjective taste. The eval saves screenshots of every design output, with and without the skill, so people can judge them for themselves. It deliberately does **not** add an automated judge of screenshots or design taste. Judges compare the HTML text. Future work, an open research question: a judge fine-tuned on one user's or a group's design preferences, a personal-taste model, instead of a generic model deciding what good design is.

## What this is not

- It is not a popularity ranking.
- It is not a security audit. Risk flags are pattern heuristics with measured, modest precision (see the README).
- `proven` is scoped. It means "helped on the tasks in this category we tested, judged by these models", and the evidence is linked so anyone can check it.
