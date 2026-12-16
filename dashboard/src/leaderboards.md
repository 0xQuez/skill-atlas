---
title: Best skills by measured lift
toc: false
---

# Which skills actually make an agent's work better?

```js
const R = FileAttachment("data/utility.json").json();
```

```js
const S = R.summary, arms = R.arms;
const RAW = "https://raw.githubusercontent.com/0xQuez/skill-atlas/main/";
const cats = [...new Set(arms.map((a) => a.category))];
const fmt = (a) => `${a.win_rate.toFixed(2)} [${a.ci_low.toFixed(2)}, ${a.ci_high.toFixed(2)}]`;
const ctrl = (c, k) => arms.find((a) => a.category === c && a.kind === k);
```

<div class="card answer">
  <p>Each skill's SKILL.md was given to the same agent (<code>${S.agent_model}</code>) on realistic tasks in its category. Two blind judges (${S.judge_models.join(", ")}) compared the output with and without the skill, in both orders. <b>Win rate</b> is the share of tasks the skill made better. A skill is <b>proven</b> only when the whole 90% interval is above 0.5 <i>and</i> it beats an off-topic skill (the placebo) head-to-head at least half the time. It is <b>slop</b> when the interval is entirely below 0.5, meaning it was <i>measured</i> to make the agent's work worse. That is not the same as the mass-produced "slop-skill" tag elsewhere on this site. Stars and downloads play no part.</p>
</div>

```js
const cat = view(Inputs.select(cats, {label: "Category", value: cats.includes("design") ? "design" : cats[0]}));
```

```js
const rows = arms.filter((a) => a.category === cat && a.kind === "skill").sort((a, b) => b.win_rate - a.win_rate || b.ci_low - a.ci_low);
const nf = ctrl(cat, "noise_floor"), pl = ctrl(cat, "placebo");
display(html`<p class="muted">Controls: same agent twice without a skill ${nf ? fmt(nf) : "n/a"} (should sit near 0.5); an off-topic skill ${pl ? fmt(pl) : "n/a"}.</p>`);
display(Plot.plot({
  marginLeft: 220, height: 40 + 28 * rows.length, x: {domain: [0, 1], label: "win rate vs no skill (90% interval)"},
  marks: [
    Plot.ruleX([0.5], {stroke: "currentColor", strokeDasharray: "4,3"}),
    Plot.ruleY(rows, {y: "name", x1: "ci_low", x2: "ci_high", stroke: (d) => d.status, strokeWidth: 3}),
    Plot.dot(rows, {y: "name", x: "win_rate", fill: (d) => d.status, r: 5, tip: true}),
  ],
  color: {domain: ["proven", "no_lift", "hurts"], range: ["#2ca25f", "#999", "#d7301f"], legend: true, tickFormat: (s) => s === "hurts" ? "slop (measured worse)" : s},
  y: {domain: rows.map((d) => d.name), label: null},
}));
display(Inputs.table(rows.map((d) => ({skill: d.name, status: d.status === "hurts" ? "slop (measured worse)" : d.status, "vs no skill": fmt(d), "vs placebo": d.vs_placebo ? fmt(d.vs_placebo) : "not run", stratum: d.stratum, "atlas rank": d.rank, link: d.github_url})),
  {format: {link: (u) => html`<a href=${u} target=_blank>GitHub</a>`}}));
```

```js
const shotTasks = cat === "design" ? Object.keys(rows[0]?.per_task ?? {}) : [];
const pick = cat === "design" && rows.length ? view(Inputs.select(rows.map((d) => d.name), {label: "Show outputs for"})) : null;
```

```js
if (cat === "design" && pick) {
  const d = rows.find((r) => r.name === pick);
  display(html`<div class="grid grid-cols-2">${shotTasks.map((t) => html`<div class="card"><h3>${t} · task score ${d.per_task[t]}</h3>
    <p class="muted">without skill</p><img src=${RAW + "eval/utility/run/shots/" + t + "/base.jpg"} style="width:100%">
    <p class="muted">with ${d.name}</p><img src=${RAW + "eval/utility/run/shots/" + t + "/" + d.arm + ".jpg"} style="width:100%"></div>`)}</div>`);
}
```

<p class="muted">Judge agreement (Cohen's kappa) ${S.judge_agreement.cohen_kappa}; position consistency ${S.position_consistency.consistent}. Pilot sample: 5 tasks per category, deliberately small, so only large effects can be proven; the bar stays strict and a bigger run is future work. Design screenshots below are for people to judge: design is subjective taste, and there is deliberately no automated judge of screenshots. Full method: <a href="https://github.com/0xQuez/skill-atlas/tree/main/eval/utility">eval/utility</a>.</p>
