"""Behavior of the harness: resumable, idempotent, budget-capped, and blind to which arm is which."""
import json, os, sys
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))
from eval.utility import harness  # noqa: E402
from eval.utility.llm import Ledger, BudgetExceeded, MockClient  # noqa: E402


@pytest.fixture
def run_dir(tmp_path):
    tasks = json.load(open(os.path.join(os.path.dirname(harness.__file__), "tasks.json")))["categories"]
    cands = {}
    for i, cat in enumerate(tasks):
        picked = [{"skill_id": 1000 + 10 * i + k} for k in range(2)]
        cands[cat] = {"picked": picked}
        for p in picked:
            os.makedirs(tmp_path / "skills", exist_ok=True)
            (tmp_path / "skills" / f"{p['skill_id']}.md").write_text("# Skill\nDo great work.")
    (tmp_path / "candidates.json").write_text(json.dumps({"categories": cands}))
    cfg = json.load(open(os.path.join(os.path.dirname(harness.__file__), "config.json")))
    cfg.update(out_dir=str(tmp_path), concurrency=2, budget={"max_calls": 100000, "max_total_tokens": 10**9})
    p = tmp_path / "config.json"; p.write_text(json.dumps(cfg))
    return tmp_path, str(p)


def test_a_second_run_makes_no_calls(run_dir):
    _, cfg = run_dir
    first = harness.main([cfg, "--mock"]).calls
    assert first > 0
    os.remove(os.path.join(os.path.dirname(cfg), "ledger.jsonl"))
    assert harness.main([cfg, "--mock"]).calls == 0


def test_a_crashed_run_resumes_only_the_missing_work(run_dir):
    tmp, cfg = run_dir
    harness.main([cfg, "--mock"])
    victims = sorted((tmp / "judge").rglob("*.json"))[:3]
    for v in victims:
        v.unlink()
    os.remove(tmp / "ledger.jsonl")
    assert harness.main([cfg, "--mock"]).calls == 3


def test_every_skill_is_compared_against_no_skill_in_both_orders_by_every_judge(run_dir):
    tmp, cfg = run_dir
    harness.main([cfg, "--mock"])
    c = json.load(open(cfg))
    files = list((tmp / "judge").rglob("*.json"))
    seen = {(j["task"], j["arm"], j["judge"], j["skill_position"]) for j in map(lambda f: json.load(open(f)), files)}
    some = next(iter(seen))
    for judge in c["judge_models"]:
        for pos in ("A", "B"):
            assert (some[0], some[1], judge, pos) in seen


def test_the_judge_never_sees_which_response_used_a_skill(run_dir):
    tmp, cfg = run_dir
    seen = []
    def judge_fn(prompt):
        seen.append(prompt); return json.dumps({"winner": "tie"})
    c = json.load(open(cfg)); tasks = json.load(open(os.path.join(os.path.dirname(harness.__file__), "tasks.json")))["categories"]
    ledger = Ledger(None, 10**6, 10**9); client = MockClient(ledger, judge_fn)
    gens, comps = harness.plan(c, tasks, json.load(open(tmp / "candidates.json"))["categories"])
    for g in gens[:12]:
        harness.do_gen(client, c, g)
    comp = next(x for x in comps if x["arm"][0].isdigit() and x["task"] == gens[0]["task"])
    harness.do_judge(client, c, tasks, comp)
    p = seen[-1]
    assert "<skill>" not in p and comp["arm"] not in p


def test_the_budget_is_a_hard_stop():
    ledger = Ledger(None, max_calls=2, max_total_tokens=10**9)
    client = MockClient(ledger)
    client.chat("m", [{"role": "user", "content": "x"}], 10, 0)
    client.chat("m", [{"role": "user", "content": "x"}], 10, 0)
    with pytest.raises(BudgetExceeded):
        client.chat("m", [{"role": "user", "content": "x"}], 10, 0)
    assert ledger.calls == 2


def test_unparseable_judge_output_is_rejected_not_guessed():
    assert harness.parse_verdict("I think A is better") is None
    assert harness.parse_verdict('{"winner": "b", "reason": "x"}')["winner"] == "B"
    assert harness.parse_verdict('sure: {"winner": "Tie"}')["winner"] == "tie"


def test_the_placebo_check_pits_top_skills_against_an_off_topic_skill_and_keeps_its_results_separate(run_dir):
    tmp, cfg = run_dir
    harness.main([cfg, "--mock"])
    before = sorted(p.name for p in (tmp / "judge").rglob("*.json"))
    c = json.load(open(cfg)); c["vs_placebo_top_k"] = 1; open(cfg, "w").write(json.dumps(c))
    harness.main([cfg, "--mock", "--stage", "vs-placebo"])
    vs = [json.load(open(p)) for p in (tmp / "judge_vs").rglob("*.json")]
    n_tasks = {cat: len(spec["tasks"]) for cat, spec in json.load(open(os.path.join(os.path.dirname(harness.__file__), "tasks.json")))["categories"].items()}
    assert len(vs) == sum(n * len(c["judge_models"]) * 2 for n in n_tasks.values())     # top 1 skill per category
    assert all(j["vs"].startswith("placebo-") and j["arm"][0].isdigit() for j in vs)
    assert sorted(p.name for p in (tmp / "judge").rglob("*.json")) == before          # vs-base evidence untouched
