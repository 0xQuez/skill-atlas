"""Behavior of the tier rule: what an agent is told to do with a skill."""
import itertools, os, sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "server"))
from tiers import tier, tier_sql, TIERS  # noqa: E402


def t(verdict="use", quality=90, canonical=True, slop=False, ev=None):
    return tier(verdict, quality, canonical, slop, ev)[0]


def test_a_clean_original_with_strong_quality_signals_is_promising_not_proven():
    assert t() == "promising"


def test_passing_filters_alone_is_not_an_endorsement():
    assert t(quality=65) == "unproven"
    assert t(canonical=False) == "unproven"


def test_winning_the_eval_makes_a_skill_proven_even_with_modest_quality_signals():
    assert t(quality=50, ev="proven") == "proven"


def test_tested_without_lift_is_unproven_even_if_it_looks_polished():
    assert t(quality=99, ev="no_lift") == "unproven"


def test_measured_harm_lands_in_the_slop_tier():
    assert t(ev="hurts") == "slop"


def test_caution_is_for_risk_flags_only_and_a_measurement_of_harm_outranks_it():
    assert t(verdict="caution") == "caution"
    assert t(verdict="caution", ev="hurts") == "slop"
    assert t(verdict="ignore", ev="hurts") == "ignore"


def test_the_mass_produced_slop_tag_never_produces_the_slop_tier_because_nothing_measured_it():
    assert t(slop=True) == "unproven"
    assert "slop" in TIERS


def test_safety_outranks_utility():
    assert t(verdict="caution", ev="proven") == "caution"
    assert t(verdict="ignore", ev="proven") == "ignore"


def test_ignored_skills_stay_ignored():
    assert t(verdict="ignore", quality=100) == "ignore"


def test_unknown_inputs_are_rejected():
    with pytest.raises(ValueError):
        t(verdict="maybe")
    with pytest.raises(ValueError):
        t(ev="great")


def test_sql_and_python_agree_on_every_combination():
    duckdb = pytest.importorskip("duckdb")
    combos = list(itertools.product(["use", "caution", "ignore"], [None, 30, 79, 80, 95], [True, False, None],
                                    [True, False, None], [None, "proven", "no_lift", "hurts"]))
    con = duckdb.connect()
    con.execute("CREATE TABLE c (verdict VARCHAR, quality INT, is_canonical BOOL, slop_skill BOOL, ev VARCHAR)")
    con.executemany("INSERT INTO c VALUES (?,?,?,?,?)", combos)
    got = [r[0] for r in con.execute(f"SELECT {tier_sql(eval_status='ev')} FROM c").fetchall()]
    want = [tier(*row)[0] for row in combos]
    assert got == want
    assert set(got) <= set(TIERS)
