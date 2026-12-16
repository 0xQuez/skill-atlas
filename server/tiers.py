"""Utility tiers: what an agent should do with a skill, from the strongest evidence available.

The old `verdict` (use / caution / ignore) only says whether a filter fired. "use" meant "nothing was flagged",
which is not the same as "worth installing". Tiers keep the filters and add evidence of utility on top:

  proven     the skill beat the same agent *without* it in the blind with-vs-without eval (lift CI clears the bar)
  promising  passes every filter, is the original of its copy family, and scores high on quality signals; not evaluated yet
  unproven   passes every filter, but there is no evidence it helps (not evaluated, or evaluated with no measurable lift)
  caution    a risk or quality flag fired (risk flags only; no measurement is involved)
  slop       the eval measured that the skill makes an agent's output worse (whole interval below 0.5)
  ignore     junk, a copy, a slop-skill (mass-produced), high risk, or from a known harmful collection

Two names to keep apart:
  slop-skill (field slop_skill, filter slop=)  a static tag: one of many mass-produced, near-empty
               skills from one account. It sends a skill to ignore. It is not a measurement.
  tier slop                                     a measurement: in the with-vs-without eval, the agent's
               output with this skill was worse than without it.

Safety outranks utility: a skill that wins the eval but trips a risk flag stays `caution`. A skill that
lost the eval but carries a risk flag is `slop`: the measurement is the stronger statement. This module is the single
source of truth; `tier()` (Python) and `tier_sql()` (DuckDB, for builds and filtering) must agree, and a test checks that.
"""
from __future__ import annotations

TIERS = ("proven", "promising", "unproven", "caution", "slop", "ignore")

# Quality >= 80 is where the blind judge found skills usable 73% of the time (n=182), against 39% for 60-79 (n=38)
# (eval/judged_picks.csv, one row per unique skill). Below that, quality is not evidence of anything.
PROMISING_MIN_QUALITY = 80

# Eval outcomes written by eval/utility (see lift_status there). None means "not evaluated".
EVAL_PROVEN, EVAL_NO_LIFT, EVAL_HURTS = "proven", "no_lift", "hurts"
EVAL_STATUSES = (EVAL_PROVEN, EVAL_NO_LIFT, EVAL_HURTS)


def tier(verdict: str, quality: float | None, is_canonical: bool | None, slop_skill: bool | None,
         eval_status: str | None = None) -> tuple[str, list[str]]:
    """Return (tier, extra_reasons). extra_reasons explain the tier beyond the verdict's own reasons."""
    if eval_status is not None and eval_status not in EVAL_STATUSES:
        raise ValueError(f"unknown eval_status {eval_status!r}")
    if verdict == "ignore":
        return "ignore", []
    if eval_status == EVAL_HURTS:
        return "slop", ["measured_harm"]
    if verdict == "caution":
        return "caution", (["measured_lift"] if eval_status == EVAL_PROVEN else [])
    if verdict != "use":
        raise ValueError(f"unknown verdict {verdict!r}")
    if eval_status == EVAL_PROVEN:
        return "proven", ["measured_lift"]
    if eval_status == EVAL_NO_LIFT:
        return "unproven", ["eval_no_lift"]
    if (quality or 0) >= PROMISING_MIN_QUALITY and bool(is_canonical) and not bool(slop_skill):
        return "promising", ["high_quality_signals"]
    return "unproven", []


def tier_sql(verdict="verdict", quality="quality", is_canonical="is_canonical", slop_skill="slop_skill",
             eval_status="NULL") -> str:
    """The same rule as tier(), as a DuckDB CASE expression over the given column names."""
    return (f"CASE WHEN {verdict} = 'ignore' THEN 'ignore' "
            f"WHEN {eval_status} = '{EVAL_HURTS}' THEN 'slop' "
            f"WHEN {verdict} = 'caution' THEN 'caution' "
            f"WHEN {eval_status} = '{EVAL_PROVEN}' THEN 'proven' "
            f"WHEN {eval_status} = '{EVAL_NO_LIFT}' THEN 'unproven' "
            f"WHEN coalesce({quality}, 0) >= {PROMISING_MIN_QUALITY} AND coalesce({is_canonical}, false) "
            f"AND NOT coalesce({slop_skill}, false) THEN 'promising' "
            f"ELSE 'unproven' END")
