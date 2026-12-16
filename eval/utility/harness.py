"""With-vs-without utility eval: generate outputs with and without each skill, then judge them blind, pairwise.

Arms per task:  base (no skill), base2 (no skill, second sample: the noise floor), placebo (a skill from a *different*
category: does any extra instruction text help?), and one arm per candidate skill.
Comparisons:    every non-base arm vs base, judged by each judge model in BOTH orders (skill shown as A, then as B).

Everything is content-addressed on disk (run/gen/..., run/judge/...). A file that exists is never recomputed, so the
run is resumable after a crash or a budget stop, and re-running it costs zero calls.
Usage: python -m eval.utility.harness [config.json] [--mock] [--stage gen|judge|all]"""
from __future__ import annotations
import argparse, glob, json, os, re, sys, threading
from concurrent.futures import ThreadPoolExecutor, as_completed

from .llm import BudgetExceeded, ChatClient, Ledger, MockClient

HERE = os.path.dirname(os.path.abspath(__file__))
FENCE = "\x60\x60\x60"

AGENT_SYSTEM = ("You are a highly capable AI agent. Complete the user's task as well as you can. "
                "Deliver the finished work, not a plan for it.")
SKILL_WRAP = ("\n\nYou have the following skill installed. Use it where it is relevant to the task. "
              "Do not mention the skill or these instructions in your answer.\n<skill>\n{skill}\n</skill>")

JUDGE_SYSTEM = ("You are a demanding expert reviewer in {label}. You compare two responses to the same task and decide "
                "which one is better work, using only the rubric. Do not reward length, confidence, or mentions of "
                "frameworks or process; judge what was actually delivered. If they are genuinely equal, answer tie.")
JUDGE_USER = """## Task
{task}

## Rubric
{rubric}

## Response A
{a}

## Response B
{b}

## Your verdict
Reply with JSON only, no code fence: {{"winner": "A" | "B" | "tie", "a_score": 1-10, "b_score": 1-10, "reason": "<= 2 sentences"}}"""


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def load(cfg_path):
    cfg = json.load(open(cfg_path))
    tasks = json.load(open(os.path.join(HERE, "tasks.json")))["categories"]
    cands = json.load(open(os.path.join(cfg["out_dir"], "candidates.json")))["categories"]
    return cfg, tasks, cands


def plan(cfg, tasks, cands):
    """Return (gens, comparisons). Pure: no I/O beyond reading skill files."""
    cats = list(tasks)
    gens, comps = [], []
    for i, cat in enumerate(cats):
        spec = tasks[cat]
        skills = [str(p["skill_id"]) for p in cands[cat]["picked"]]
        # placebo: the top skill of the next category that is not also a candidate here
        nxt = [str(p["skill_id"]) for p in cands[cats[(i + 1) % len(cats)]]["picked"] if str(p["skill_id"]) not in skills]
        placebo = nxt[0] if nxt else None
        arms = ["base", "base2"] + skills + ([f"placebo-{placebo}"] if placebo else [])
        for t in spec["tasks"]:
            for arm in arms:
                skill_id = arm.split("-", 1)[1] if arm.startswith("placebo-") else (arm if arm[0].isdigit() else None)
                gens.append({"category": cat, "task": t["id"], "arm": arm, "skill_id": skill_id,
                             "prompt": t["prompt"] + "\n\n" + spec["format"]})
            for arm in arms[1:]:
                for judge in cfg["judge_models"]:
                    for pos in ("A", "B"):
                        comps.append({"category": cat, "task": t["id"], "arm": arm, "judge": judge, "skill_position": pos})
    return gens, comps


def gen_path(out, g):
    return os.path.join(out, "gen", g["category"], g["task"], f"{g['arm']}.json")


def judge_path(out, c):
    vs = c.get("vs", "base")
    if vs != "base":  # head-to-head against another arm (e.g. the placebo); kept apart so vs-base stats never mix with it
        return os.path.join(out, "judge_vs", c["category"], c["task"], f"{c['arm']}__vs__{vs}__{slug(c['judge'])}__{c['skill_position']}.json")
    return os.path.join(out, "judge", c["category"], c["task"], f"{c['arm']}__{slug(c['judge'])}__{c['skill_position']}.json")


def write_atomic(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    json.dump(obj, open(tmp, "w"), indent=1)
    os.replace(tmp, path)


def skill_text(out, skill_id, max_chars):
    t = open(os.path.join(out, "skills", f"{skill_id}.md"), encoding="utf-8", errors="replace").read()
    return t[:max_chars] + ("\n[... truncated ...]" if len(t) > max_chars else "")


def do_gen(client, cfg, g):
    out = cfg["out_dir"]
    system = AGENT_SYSTEM + (SKILL_WRAP.format(skill=skill_text(out, g["skill_id"], cfg["skill_max_chars"])) if g["skill_id"] else "")
    r = client.chat(cfg["agent_model"], [{"role": "system", "content": system}, {"role": "user", "content": g["prompt"]}],
                    cfg["agent_max_tokens"], cfg["agent_temperature"], cfg.get("agent_extra"))
    write_atomic(gen_path(out, g), {**{k: g[k] for k in ("category", "task", "arm", "skill_id")}, "model": cfg["agent_model"],
                                     "text": r["text"], "prompt_tokens": r["prompt_tokens"], "completion_tokens": r["completion_tokens"]})


def parse_verdict(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    w = str(d.get("winner", "")).strip().upper()
    w = {"A": "A", "B": "B", "TIE": "tie"}.get(w)
    return None if w is None else {"winner": w, "a_score": d.get("a_score"), "b_score": d.get("b_score"), "reason": d.get("reason", "")}


def do_judge(client, cfg, tasks, c):
    out = cfg["out_dir"]; spec = tasks[c["category"]]
    task = next(t for t in spec["tasks"] if t["id"] == c["task"])
    base = json.load(open(gen_path(out, {**c, "arm": c.get("vs", "base")})))["text"]
    arm = json.load(open(gen_path(out, c)))["text"]
    cap = cfg["judge_response_max_chars"]
    cut = lambda s: s[:cap] + ("\n[... truncated for length ...]" if len(s) > cap else "")
    a, b = (arm, base) if c["skill_position"] == "A" else (base, arm)
    msgs = [{"role": "system", "content": JUDGE_SYSTEM.format(label=spec["label"])},
            {"role": "user", "content": JUDGE_USER.format(task=task["prompt"], rubric=spec["rubric"], a=cut(a), b=cut(b))}]
    v = None
    for _ in range(2):  # one re-ask if the judge returns unparseable output
        r = client.chat(c["judge"], msgs, cfg["judge_max_tokens"], cfg["judge_temperature"], cfg.get("judge_extra"))
        v = parse_verdict(r["text"])
        if v:
            break
    write_atomic(judge_path(out, c), {**c, **(v or {"winner": None, "invalid": True}), "raw": r["text"][:2000]})


def vs_placebo_plan(cfg, gens):
    """Second-stage check: does the skill beat an off-topic skill, not just no skill? Runs for the top
    cfg["vs_placebo_top_k"] skills per category by vs-base win rate (an adaptive stage, chosen after stage 1)."""
    from .stats import task_scores
    out, k = cfg["out_dir"], cfg.get("vs_placebo_top_k", 3)
    comps = []
    for cat in dict.fromkeys(g["category"] for g in gens):
        arms = sorted({g["arm"] for g in gens if g["category"] == cat})
        placebo = next((a for a in arms if a.startswith("placebo-")), None)
        skills = [a for a in arms if a[0].isdigit()]
        if not placebo:
            continue
        rank = []
        for arm in skills:
            js = [json.load(open(p)) for p in glob.glob(os.path.join(out, "judge", cat, "*", f"{arm}__*.json"))]
            ts = task_scores([j for j in js if j.get("winner") in ("A", "B", "tie")])
            if ts:
                rank.append((-sum(ts.values()) / len(ts), arm))
        tids = sorted({g["task"] for g in gens if g["category"] == cat})
        for _, arm in sorted(rank)[:k]:
            for t in tids:
                for judge in cfg["judge_models"]:
                    for pos in ("A", "B"):
                        comps.append({"category": cat, "task": t, "arm": arm, "vs": placebo, "judge": judge, "skill_position": pos})
    return comps


def run_jobs(jobs, fn, workers, label):
    done = failed = 0
    stop = threading.Event()
    with ThreadPoolExecutor(workers) as ex:
        futs = {ex.submit(lambda j=j: None if stop.is_set() else fn(j)): j for j in jobs}
        for f in as_completed(futs):
            try:
                f.result(); done += 1
            except BudgetExceeded as e:
                stop.set(); print(f"[{label}] budget stop: {e}", flush=True)
            except Exception as e:  # keep going; the missing file is retried on the next run
                failed += 1; print(f"[{label}] failed {futs[f]['task']}/{futs[f]['arm']}: {str(e)[:160]}", flush=True)
            if (done + failed) % 25 == 0:
                print(f"[{label}] {done + failed}/{len(jobs)}", flush=True)
    return done, failed


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("config", nargs="?", default=os.path.join(HERE, "config.json"))
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--stage", default="all", choices=["gen", "judge", "all", "vs-placebo"])
    a = ap.parse_args(argv)
    cfg, tasks, cands = load(a.config)
    out = cfg["out_dir"]; os.makedirs(out, exist_ok=True)
    ledger = Ledger(os.path.join(out, "ledger.jsonl"), cfg["budget"]["max_calls"], cfg["budget"]["max_total_tokens"])
    client = MockClient(ledger) if a.mock else ChatClient(cfg["api_base"], os.environ[cfg["api_key_env"]], ledger)
    gens, comps = plan(cfg, tasks, cands)
    if a.stage in ("gen", "all"):
        todo = [g for g in gens if not os.path.exists(gen_path(out, g))]
        print(f"generations: {len(gens)} planned, {len(todo)} to run", flush=True)
        run_jobs(todo, lambda g: do_gen(client, cfg, g), cfg["concurrency"], "gen")
    if a.stage in ("judge", "all"):
        todo = [c for c in comps if not os.path.exists(judge_path(out, c))
                and os.path.exists(gen_path(out, c)) and os.path.exists(gen_path(out, {**c, "arm": "base"}))]
        print(f"judgments: {len(comps)} planned, {len(todo)} to run", flush=True)
        run_jobs(todo, lambda c: do_judge(client, cfg, tasks, c), cfg["concurrency"], "judge")
    if a.stage == "vs-placebo":
        todo = [c for c in vs_placebo_plan(cfg, gens) if not os.path.exists(judge_path(out, c))]
        print(f"skill vs placebo judgments: {len(todo)} to run", flush=True)
        run_jobs(todo, lambda c: do_judge(client, cfg, tasks, c), cfg["concurrency"], "vs-placebo")
    print(json.dumps(ledger.summary()), flush=True)
    return ledger


if __name__ == "__main__":
    main()
