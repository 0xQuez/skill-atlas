import json, os, sys
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "server"))
from evidence import Evidence, parse_github_url, is_sha  # noqa: E402
from tiers import tier  # noqa: E402


@pytest.mark.parametrize("url,expected", [
    ("https://github.com/Anthropics/Skills/blob/main/skills/frontend-design/SKILL.md", ("anthropics/skills", "skills/frontend-design/SKILL.md")),
    ("https://github.com/anthropics/skills/tree/main/skills/frontend-design", ("anthropics/skills", "skills/frontend-design/SKILL.md")),
    ("https://raw.githubusercontent.com/anthropics/skills/main/skills/x/SKILL.md", ("anthropics/skills", "skills/x/SKILL.md")),
    ("github.com/anthropics/skills", ("anthropics/skills", None)),
    ("anthropics/skills", ("anthropics/skills", None)),
    ("https://github.com/a/b.git", ("a/b", None)),
])
def test_github_urls_in_the_forms_people_paste_resolve_to_repo_and_skill_path(url, expected):
    assert parse_github_url(url) == expected


@pytest.mark.parametrize("bad", ["", "https://gitlab.com/a/b", "https://github.com/onlyowner", "just-a-word"])
def test_non_github_input_is_rejected_not_guessed(bad):
    with pytest.raises(ValueError):
        parse_github_url(bad)


def test_sha_detection():
    assert is_sha("a" * 40) and not is_sha("a" * 39) and not is_sha("https://github.com/a/b")


def _ev(tmp_path, entries):
    p = tmp_path / "evidence.json"
    p.write_text(json.dumps(entries))
    return Evidence(str(p))


def _e(cat, wr, lo, hi, status, sha=None):
    return {"category": cat, "win_rate": wr, "ci_low": lo, "ci_high": hi, "status": status, "file_sha": sha}


def test_leaderboard_ranks_by_measured_lift_then_certainty_and_stays_in_category(tmp_path):
    ev = _ev(tmp_path, {"1": _e("design", 0.6, 0.3, 0.8, "no_lift"), "2": _e("design", 0.9, 0.6, 0.99, "proven"),
                        "3": _e("design", 0.6, 0.4, 0.8, "no_lift"), "4": _e("copywriting", 1.0, 0.7, 1.0, "proven")})
    assert [r["skill_id"] for r in ev.leaderboard("design")] == [2, 3, 1]
    assert ev.categories() == ["copywriting", "design"]


def test_measured_evidence_changes_the_tier_an_agent_sees(tmp_path):
    ev = _ev(tmp_path, {"10": _e("design", 0.9, 0.6, 0.99, "proven", "f" * 40), "11": _e("design", 0.1, 0.01, 0.4, "hurts")})
    # same static signals; only the measurement differs
    assert tier("use", 90, True, False, ev.status(10))[0] == "proven"
    assert tier("use", 90, True, False, ev.status(11))[0] == "slop"   # measured harm is its own tier
    assert tier("use", 90, True, False, ev.status(12))[0] == "promising"   # not evaluated -> static signals
    assert ev.by_sha["f" * 40] == 10


def test_missing_evidence_file_means_nothing_evaluated(tmp_path):
    ev = Evidence(str(tmp_path / "nope.json"))
    assert ev.status(1) is None and ev.leaderboard("design") == []


def test_corrupt_status_fails_loudly(tmp_path):
    with pytest.raises(ValueError):
        _ev(tmp_path, {"1": _e("design", 0.5, 0.2, 0.8, "maybe")})
