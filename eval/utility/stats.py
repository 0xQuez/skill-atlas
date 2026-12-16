"""Turn blind pairwise judgments into a per-skill win rate, an interval, and a status (proven / no_lift / hurts).

Unit of evidence is the *task*, not the judgment: judgments on one task are correlated (same two outputs), so they are
averaged into one per-task score in [0, 1] (1 = the skill arm won every judge in both orders, 0.5 = even, 0 = lost every
one). Position-inconsistent verdicts (a judge picks "whichever is first") cancel out to 0.5 by construction.

The win rate gets a Jeffreys Beta(0.5, 0.5) posterior with the per-task scores as fractional successes. With 5 tasks,
a skill needs roughly 4.5/5 to clear a 90% lower bound of 0.5. That is deliberately strict for a pilot.
"""
from __future__ import annotations
from collections import defaultdict
from scipy.stats import beta as _beta

EVAL_PROVEN, EVAL_NO_LIFT, EVAL_HURTS = "proven", "no_lift", "hurts"


def judgment_score(winner: str, skill_position: str) -> float:
    """Score one judgment from the skill arm's point of view. winner in {A, B, tie}; skill_position in {A, B}."""
    if winner not in ("A", "B", "tie") or skill_position not in ("A", "B"):
        raise ValueError((winner, skill_position))
    if winner == "tie":
        return 0.5
    return 1.0 if winner == skill_position else 0.0


def task_scores(judgments: list[dict]) -> dict[str, float]:
    """judgments: [{task, winner, skill_position, ...}] for ONE skill -> {task: mean score over judges and orders}."""
    acc = defaultdict(list)
    for j in judgments:
        acc[j["task"]].append(judgment_score(j["winner"], j["skill_position"]))
    return {t: sum(v) / len(v) for t, v in acc.items()}


def win_rate_interval(scores: list[float], level: float = 0.90) -> tuple[float, float, float]:
    """(mean, lower, upper) of the Jeffreys posterior over per-task scores."""
    n = len(scores)
    if n == 0:
        return (float("nan"), 0.0, 1.0)
    s = sum(scores)
    a, b = 0.5 + s, 0.5 + n - s
    tail = (1 - level) / 2
    return (s / n, float(_beta.ppf(tail, a, b)), float(_beta.ppf(1 - tail, a, b)))


def lift_status(lower: float, upper: float, bar: float = 0.5) -> str:
    """proven if the whole interval is above the bar, hurts if the whole interval is below 0.5, else no_lift."""
    if lower > bar:
        return EVAL_PROVEN
    if upper < 0.5:
        return EVAL_HURTS
    return EVAL_NO_LIFT


def judge_agreement(judgments: list[dict]) -> dict:
    """Agreement between judge models on each (skill, task): each judge's order-averaged score mapped to win/tie/loss.
    Returns raw agreement and Cohen's kappa over the comparisons that every judge scored."""
    per = defaultdict(lambda: defaultdict(list))
    for j in judgments:
        per[(j["skill"], j["task"])][j["judge"]].append(judgment_score(j["winner"], j["skill_position"]))
    judges = sorted({j["judge"] for j in judgments})
    if len(judges) < 2:
        return {"judges": judges, "n": 0}
    lab = lambda v: "win" if v > 0.5 else ("loss" if v < 0.5 else "tie")
    pairs = []
    for _, d in per.items():
        if all(k in d for k in judges[:2]):
            pairs.append(tuple(lab(sum(d[k]) / len(d[k])) for k in judges[:2]))
    n = len(pairs)
    if n == 0:
        return {"judges": judges, "n": 0}
    po = sum(a == b for a, b in pairs) / n
    cats = ("win", "tie", "loss")
    pe = sum((sum(a == c for a, _ in pairs) / n) * (sum(b == c for _, b in pairs) / n) for c in cats)
    kappa = (po - pe) / (1 - pe) if pe < 1 else 1.0
    return {"judges": judges[:2], "n": n, "raw_agreement": round(po, 3), "cohen_kappa": round(kappa, 3)}


def position_consistency(judgments: list[dict]) -> dict:
    """Share of (skill, task, judge) where swapping the order did not change which *arm* won (ties count as consistent
    only if both orders tie), and how often judges picked whichever response was shown first."""
    per = defaultdict(dict)
    first = total = 0
    for j in judgments:
        per[(j["skill"], j["task"], j["judge"])][j["skill_position"]] = j["winner"]
        if j["winner"] != "tie":
            total += 1; first += j["winner"] == "A"
    both = [d for d in per.values() if "A" in d and "B" in d]
    cons = sum(judgment_score(d["A"], "A") == judgment_score(d["B"], "B") for d in both)
    return {"pairs": len(both), "consistent": round(cons / len(both), 3) if both else None,
            "first_position_win_share": round(first / total, 3) if total else None}
