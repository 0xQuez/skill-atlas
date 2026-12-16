"""Aggregate the utility pilot into results.json, evidence.json and REPORT.md.

Reads only the content-addressed files the harness wrote (run/gen, run/judge, run/ledger.jsonl), so it is free to
re-run at any time, including mid-run (missing judgments simply shrink n).

    python -m eval.utility.report [eval/utility/config.json]
"""
from __future__ import annotations
import glob, json, os, sys, statistics as st
from collections import defaultdict
from . import stats
from .harness import load

B = "\x60"
REPO_URL = "https://github.com/0xQuez/skill-atlas/blob/main/"


def _pearson(x, y):
    if len(x) < 3 or st.pstdev(x) == 0 or st.pstdev(y) == 0:
        return None
    mx, my = st.mean(x), st.mean(y)
    return round(sum((a - mx) * (b - my) for a, b in zip(x, y)) / (len(x) * st.pstdev(x) * st.pstdev(y)), 3)


def main(argv=None):
    argv = argv or sys.argv[1:]
    cfg, tasks, cands = load(argv[0] if argv else "eval/utility/config.json")
    out = cfg["out_dir"]
    level, bar = cfg.get("proven_interval", 0.9), cfg.get("proven_lower_bound", 0.5)
    judgments = []
    for p in glob.glob(os.path.join(out, "judge", "*", "*", "*.json")):
        j = json.load(open(p))
        if j.get("winner") in ("A", "B", "tie"):
            j["skill"] = j["arm"]
            judgments.append(j)
    invalid = sum(1 for p in glob.glob(os.path.join(out, "judge", "*", "*", "*.json")) if json.load(open(p)).get("winner") not in ("A", "B", "tie"))
    gen_len = {}
    for p in glob.glob(os.path.join(out, "gen", "*", "*", "*.json")):
        g = json.load(open(p))
        gen_len[(g["category"], g["task"], g["arm"])] = len(g["text"])
    meta = {str(p["skill_id"]): {**p, "category": cat} for cat, c in cands.items() for p in c["picked"]}

    vs_by_arm = defaultdict(list)
    for p in glob.glob(os.path.join(out, "judge_vs", "*", "*", "*.json")):
        j = json.load(open(p))
        if j.get("winner") in ("A", "B", "tie"):
            vs_by_arm[(j["category"], j["arm"])].append(j)
    by_arm = defaultdict(list)
    for j in judgments:
        by_arm[(j["category"], j["arm"])].append(j)

    rows, len_x, len_y = [], [], []
    for (cat, arm), js in sorted(by_arm.items()):
        ts = stats.task_scores(js)
        mean, lo, hi = stats.win_rate_interval(list(ts.values()), level)
        per_judge = {}
        for jm in cfg["judge_models"]:
            sub = [j for j in js if j["judge"] == jm]
            if sub:
                per_judge[jm] = round(st.mean(stats.task_scores(sub).values()), 3)
        kind = "noise_floor" if arm == "base2" else ("placebo" if arm.startswith("placebo-") else "skill")
        sid = arm.split("-", 1)[1] if kind == "placebo" else (arm if kind == "skill" else None)
        m = meta.get(sid, {}) if sid else {}
        for t, s in ts.items():
            b = gen_len.get((cat, t, "base")); a = gen_len.get((cat, t, arm))
            if a and b and kind == "skill":
                len_x.append(a / b); len_y.append(s)
        vs = None
        if (cat, arm) in vs_by_arm:
            vts = stats.task_scores(vs_by_arm[(cat, arm)])
            vm, vlo, vhi = stats.win_rate_interval(list(vts.values()), level)
            vs = {"opponent": vs_by_arm[(cat, arm)][0]["vs"], "tasks": len(vts), "win_rate": round(vm, 3),
                  "ci_low": round(vlo, 3), "ci_high": round(vhi, 3), "per_task": {k: round(v, 3) for k, v in sorted(vts.items())}}
        status_vs_base = stats.lift_status(lo, hi, bar) if ts else None
        # proven needs two things: confident lift over no skill, AND not losing head-to-head to an off-topic skill
        # (otherwise the lift is "any long system prompt helps", not this skill's content)
        status = status_vs_base
        if status == stats.EVAL_PROVEN and (vs is None or vs["win_rate"] < 0.5):
            status = stats.EVAL_NO_LIFT
        rows.append({"category": cat, "arm": arm, "kind": kind, "vs_placebo": vs, "status_vs_base": status_vs_base, "skill_id": sid, "name": m.get("name"),
                     "github_url": m.get("github_url"), "file_sha": m.get("file_sha"), "stratum": m.get("stratum"),
                     "rank": m.get("rk"), "quality": m.get("quality"), "stars": m.get("max_stars"),
                     "tasks": len(ts), "judgments": len(js), "win_rate": round(mean, 3), "ci_low": round(lo, 3),
                     "ci_high": round(hi, 3), "status": status,
                     "per_task": {k: round(v, 3) for k, v in sorted(ts.items())}, "per_judge": per_judge})

    skill_j = [j for j in judgments if not j["arm"].startswith("placebo-") and j["arm"] != "base2"]
    summary = {
        "judgments_valid": len(judgments), "judgments_invalid": invalid,
        "judge_agreement": stats.judge_agreement(skill_j),
        "position_consistency": stats.position_consistency(skill_j),
        "length_ratio_vs_task_score_pearson": _pearson(len_x, len_y),
        "interval": level, "proven_lower_bound": bar,
        "agent_model": cfg["agent_model"], "judge_models": cfg["judge_models"],
    }
    led = os.path.join(out, "ledger.jsonl")
    if os.path.exists(led):
        by = defaultdict(lambda: {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0})
        for line in open(led):
            e = json.loads(line)
            d = by[e.get("model", "?")]
            d["cost_usd"] = round(d.get("cost_usd", 0) + (e.get("cost") or 0), 4); d["calls"] += 1; d["prompt_tokens"] += e.get("prompt_tokens") or 0; d["completion_tokens"] += e.get("completion_tokens") or 0
        summary["usage"] = dict(by)
        summary["usage_total"] = {k: round(sum(d.get(k, 0) for d in by.values()), 4) for k in ("calls", "prompt_tokens", "completion_tokens", "cost_usd")}
    results = {"summary": summary, "arms": rows}
    json.dump(results, open(os.path.join(out, "results.json"), "w"), indent=1)

    # evidence.json: what the API/tier layer consumes, keyed by skill_id, with file_sha for content lookup.
    ev = {}
    for r in rows:
        if r["kind"] != "skill":
            continue
        arts = {}
        for t in r["per_task"]:
            g = os.path.join(out, "gen", r["category"], t, r["arm"] + ".json")
            b = os.path.join(out, "gen", r["category"], t, "base.json")
            a = {"with_skill": REPO_URL + g, "without_skill": REPO_URL + b}
            shot = os.path.join(out, "shots", t, r["arm"] + ".jpg")
            if os.path.exists(shot):
                a["with_skill_screenshot"] = REPO_URL + shot
                a["without_skill_screenshot"] = REPO_URL + os.path.join(out, "shots", t, "base.jpg")
            arts[t] = a
        ev[r["skill_id"]] = {k: r[k] for k in ("category", "name", "file_sha", "github_url", "tasks", "win_rate",
                                                 "ci_low", "ci_high", "status", "status_vs_base", "vs_placebo", "per_task", "per_judge")}
        ev[r["skill_id"]]["artifacts"] = arts
        ev[r["skill_id"]]["eval"] = f"utility-pilot-v1 ({cfg['agent_model']}; judges {', '.join(cfg['judge_models'])})"
    json.dump(ev, open(os.path.join(out, "evidence.json"), "w"), indent=1)

    # REPORT.md
    L = ["# Utility pilot: does injecting a skill make the agent's output better?", "",
         f"Agent {B}{cfg['agent_model']}{B}, judges {', '.join(B + j + B for j in cfg['judge_models'])} (blind, both orders). "
         f"Win rate = share of tasks the with-skill output beat the same agent without the skill; {int(level*100)}% Jeffreys interval "
         f"over tasks. **proven** = lower bound > {bar} vs no skill AND the skill wins at least half the time head-to-head against "
         f"an off-topic skill (placebo); **hurts** = upper bound < 0.5 vs no skill. The placebo check ran for the top "
         f"{cfg.get('vs_placebo_top_k', 3)} skills per category.", "",
         "## Controls", "", "| category | noise floor (base vs base) | placebo (off-category skill) |", "|---|---|---|"]
    for cat in tasks:
        nf = next((r for r in rows if r["category"] == cat and r["kind"] == "noise_floor"), None)
        pl = next((r for r in rows if r["category"] == cat and r["kind"] == "placebo"), None)
        f = lambda r: f"{r['win_rate']:.2f} [{r['ci_low']:.2f}, {r['ci_high']:.2f}]" if r else "n/a"
        L.append(f"| {cat} | {f(nf)} | {f(pl)}{' ' + (pl['name'] or '') if pl else ''} |")
    for cat in tasks:
        L += ["", f"## {tasks[cat].get('label', cat)}", "", "| skill | stratum | atlas rank | vs no skill [CI] | vs placebo [CI] | status | per judge (vs no skill) |", "|---|---|---|---|---|---|---|"]
        rs = sorted([r for r in rows if r["category"] == cat and r["kind"] == "skill"], key=lambda r: (-r["win_rate"], -r["ci_low"]))
        for r in rs:
            pj = " / ".join(f"{v:.2f}" for v in r["per_judge"].values())
            v = r["vs_placebo"]
            vtxt = f"{v['win_rate']:.2f} [{v['ci_low']:.2f}, {v['ci_high']:.2f}]" if v else "not run"
            L.append(f"| [{r['name']}]({r['github_url']}) | {r['stratum']} | {r['rank']} | {r['win_rate']:.2f} [{r['ci_low']:.2f}, {r['ci_high']:.2f}] | {vtxt} | {r['status']} | {pj} |")
    harm = [r for r in rows if r["kind"] == "skill" and r["status"] == "hurts"]
    L += ["", "## Slop: skills measured to make the agent's work worse (tier " + B + "slop" + B + ", interval entirely below 0.5)", ""] + ([f"- {r['category']}: [{r['name']}]({r['github_url']}) {r['win_rate']:.2f} [{r['ci_low']:.2f}, {r['ci_high']:.2f}]" for r in harm] or ["- none at this sample size"])
    s = summary
    L += ["", "## Judge reliability", "",
          f"- Judge agreement (win/tie/loss per skill×task): {json.dumps(s['judge_agreement'])}",
          f"- Position consistency: {json.dumps(s['position_consistency'])}",
          f"- Correlation of (with-skill length / without-skill length) with task score: {s['length_ratio_vs_task_score_pearson']}",
          f"- Valid judgments {s['judgments_valid']}, unparseable {s['judgments_invalid']}"]
    if "usage_total" in s:
        L += ["", "## Spend", "", f"- Total: {json.dumps(s['usage_total'])}"] + [f"- {k}: {json.dumps(v)}" for k, v in s["usage"].items()]
    open(os.path.join(os.path.dirname(out), "REPORT.md"), "w").write("\n".join(L) + "\n")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
