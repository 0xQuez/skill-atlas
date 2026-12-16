"""Behavior of the utility statistics: when does a skill count as proven, harmful, or neither?"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))
from eval.utility.stats import (judgment_score, task_scores, win_rate_interval, lift_status,  # noqa: E402
                                judge_agreement, position_consistency)


def judgments(outcomes, skill="s", judges=("j1", "j2")):
    """outcomes: {task: 'win'|'loss'|'tie'|'first'} -> judgments in both orders from every judge.
    'first' simulates a judge that always picks whatever is shown first."""
    out = []
    for task, o in outcomes.items():
        for judge in judges:
            for pos in ("A", "B"):
                other = "B" if pos == "A" else "A"
                w = {"win": pos, "loss": other, "tie": "tie", "first": "A"}[o]
                out.append({"skill": skill, "task": task, "judge": judge, "skill_position": pos, "winner": w})
    return out


def status(outcomes):
    s = list(task_scores(judgments(outcomes)).values())
    m, lo, hi = win_rate_interval(s)
    return lift_status(lo, hi), m


def test_a_skill_that_wins_every_task_is_proven():
    assert status({f"t{i}": "win" for i in range(5)})[0] == "proven"


def test_a_skill_that_loses_every_task_is_flagged_as_harmful():
    assert status({f"t{i}": "loss" for i in range(5)})[0] == "hurts"


def test_a_mixed_record_is_not_enough_to_prove_anything():
    st, m = status({"t0": "win", "t1": "win", "t2": "win", "t3": "loss", "t4": "tie"})
    assert st == "no_lift" and 0.5 < m < 1


def test_a_judge_that_always_picks_the_first_response_cancels_out():
    st, m = status({f"t{i}": "first" for i in range(5)})
    assert m == 0.5 and st == "no_lift"


def test_one_lucky_task_is_not_proof():
    assert status({"t0": "win"})[0] == "no_lift"


def test_more_tasks_narrow_the_interval():
    _, lo5, hi5 = win_rate_interval([0.8] * 5)
    _, lo20, hi20 = win_rate_interval([0.8] * 20)
    assert hi20 - lo20 < hi5 - lo5


def test_ties_score_half():
    assert judgment_score("tie", "A") == 0.5


def test_judge_agreement_is_perfect_when_judges_agree_and_drops_when_they_dont():
    agree = judgments({"t0": "win", "t1": "loss", "t2": "tie"})
    assert judge_agreement(agree)["raw_agreement"] == 1.0
    split = [j if j["judge"] == "j1" else {**j, "winner": "B" if j["skill_position"] == "A" else "A"} for j in judgments({"t0": "win", "t1": "win"})]
    assert judge_agreement(split)["raw_agreement"] == 0.0


def test_position_bias_is_visible():
    pc = position_consistency(judgments({"t0": "first", "t1": "first"}))
    assert pc["consistent"] == 0.0 and pc["first_position_win_share"] == 1.0
