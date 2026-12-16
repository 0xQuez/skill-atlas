# Utility pilot: does injecting a skill make the agent's output better?

Agent `deepseek/deepseek-v4.1-flash-1017`, judges `qwen/qwen4-max`, `z-ai/glm-5.4` (blind, both orders). Win rate = share of tasks the with-skill output beat the same agent without the skill; 90% Jeffreys interval over tasks. **proven** = lower bound > 0.5 vs no skill AND the skill wins at least half the time head-to-head against an off-topic skill (placebo); **hurts** = upper bound < 0.5 vs no skill. The placebo check ran for the top 3 skills per category.

## Controls

| category | noise floor (base vs base) | placebo (off-category skill) |
|---|---|---|
| design | 0.50 [0.19, 0.81] | 0.72 [0.36, 0.94] agent-introspection-debugging |
| software-engineering | 0.57 [0.24, 0.86] | 0.70 [0.34, 0.92] marketing-psychology |
| marketing | 0.35 [0.10, 0.70] | 0.90 [0.55, 0.99] brand-voice |
| copywriting | 0.75 [0.39, 0.94] | 0.60 [0.26, 0.87] analytics-events |
| data-analysis | 0.27 [0.06, 0.63] | 0.55 [0.22, 0.84] design-system |

## Design / frontend

| skill | stratum | atlas rank | vs no skill [CI] | vs placebo [CI] | status | per judge (vs no skill) |
|---|---|---|---|---|---|---|
| [dsn-design-system](https://github.com/Matrixx0070/sudo-skills/blob/HEAD/docs/skills/dsn-design-system/SKILL.md) | long_tail | 1104760 | 0.95 [0.62, 1.00] | 0.65 [0.30, 0.90] | proven | 1.00 / 0.90 |
| [frontend-design](https://github.com/anthropics/claude-code/blob/HEAD/plugins/frontend-design/skills/frontend-design/SKILL.md) | top | 314 | 0.90 [0.55, 0.99] | 0.93 [0.58, 0.99] | proven | 1.00 / 0.80 |
| [web-design-guidelines](https://github.com/nexu-io/open-design/blob/HEAD/skills/web-design-guidelines/SKILL.md) | top | 611 | 0.90 [0.55, 0.99] | 0.65 [0.30, 0.90] | proven | 1.00 / 0.80 |
| [design-system](https://github.com/affaan-m/ECC/blob/HEAD/skills/design-system/SKILL.md) | top | 182 | 0.82 [0.46, 0.97] | not run | no_lift | 0.90 / 0.75 |
| [n8n:design-system](https://github.com/n8n-io/n8n/blob/HEAD/.agents/skills/design-system/SKILL.md) | top | 222 | 0.62 [0.28, 0.89] | not run | no_lift | 0.60 / 0.65 |
| [figma-create-design-system-rules](https://github.com/nexu-io/open-design/blob/HEAD/skills/figma-create-design-system-rules/SKILL.md) | top | 650 | 0.60 [0.26, 0.87] | not run | no_lift | 0.60 / 0.60 |
| [landing-page-startup](https://github.com/manfromtunis/melek-skills/blob/HEAD/landing-page-startup/skill.md) | long_tail | 392906 | 0.45 [0.16, 0.78] | not run | no_lift | 0.40 / 0.50 |
| [bi-design-system](https://github.com/Devinga-com-br/bi-saas/blob/HEAD/skills/bi-design-system/SKILL.md) | long_tail | 863771 | 0.45 [0.16, 0.78] | not run | no_lift | 0.40 / 0.50 |

## Software engineering

| skill | stratum | atlas rank | vs no skill [CI] | vs placebo [CI] | status | per judge (vs no skill) |
|---|---|---|---|---|---|---|
| [tdd-workflow](https://github.com/affaan-m/ECC/blob/HEAD/.agents/skills/tdd-workflow/SKILL.md) | top | 98 | 0.82 [0.46, 0.97] | 0.50 [0.19, 0.81] | no_lift | 0.90 / 0.75 |
| [quarkus-tdd](https://github.com/affaan-m/ECC/blob/HEAD/docs/ja-JP/skills/quarkus-tdd/SKILL.md) | top | 96 | 0.80 [0.44, 0.96] | 0.62 [0.28, 0.89] | no_lift | 0.90 / 0.70 |
| [debugging-executions](https://github.com/n8n-io/n8n/blob/HEAD/packages/@n8n/instance-ai/skills/debugging-executions/SKILL.md) | top | 216 | 0.78 [0.41, 0.95] | 0.38 [0.11, 0.72] | no_lift | 0.70 / 0.85 |
| [proof-refactoring-assistant](https://github.com/ArabelaTso/Skills-4-SE/blob/HEAD/skills/proof-refactoring-assistant/SKILL.md) | long_tail | 134631 | 0.75 [0.39, 0.94] | not run | no_lift | 0.80 / 0.70 |
| [n8n:human-like-code-review](https://github.com/n8n-io/n8n/blob/HEAD/.agents/skills/human-like-code-review/SKILL.md) | top | 219 | 0.72 [0.36, 0.94] | not run | no_lift | 0.70 / 0.75 |
| [agent-introspection-debugging](https://github.com/affaan-m/ECC/blob/HEAD/docs/ja-JP/skills/agent-introspection-debugging/SKILL.md) | top | 64 | 0.70 [0.34, 0.92] | not run | no_lift | 0.70 / 0.70 |
| [loom-requesting-code-review](https://github.com/xiqin/loom/blob/HEAD/skills/loom-requesting-code-review/SKILL.md) | long_tail | 434706 | 0.57 [0.24, 0.86] | not run | no_lift | 0.65 / 0.50 |
| [code-review-validation](https://github.com/lqdev/podcast-tui/blob/HEAD/.github/skills/code-review-validation/SKILL.md) | long_tail | 664127 | 0.57 [0.24, 0.86] | not run | no_lift | 0.65 / 0.50 |

## Marketing

| skill | stratum | atlas rank | vs no skill [CI] | vs placebo [CI] | status | per judge (vs no skill) |
|---|---|---|---|---|---|---|
| [gtm-present](https://github.com/thedaviddias/Front-End-Checklist/blob/HEAD/skills/gtm-present/SKILL.md) | top | 1143 | 0.82 [0.46, 0.97] | 0.60 [0.26, 0.87] | no_lift | 0.70 / 0.95 |
| [marketing-seo-structured-data](https://github.com/scanady/nexus-skills/blob/HEAD/skills/marketing-seo-structured-data/SKILL.md) | long_tail | 858015 | 0.80 [0.44, 0.96] | 0.60 [0.26, 0.87] | no_lift | 0.80 / 0.80 |
| [marketing-plan](https://github.com/sickn33/agentic-awesome-skills/blob/HEAD/skills/marketing-plan/SKILL.md) | top | 2467 | 0.70 [0.34, 0.92] | 0.50 [0.19, 0.81] | no_lift | 0.60 / 0.80 |
| [adam-lyttle-marketing](https://github.com/pikespeak/adam-lyttle-marketing-skills/blob/HEAD/skills/codex/adam-lyttle-marketing/SKILL.md) | long_tail | 648710 | 0.70 [0.34, 0.92] | not run | no_lift | 0.70 / 0.70 |
| [screenshots-marketing](https://github.com/nexu-io/open-design/blob/HEAD/skills/screenshots-marketing/SKILL.md) | top | 784 | 0.60 [0.26, 0.87] | not run | no_lift | 0.50 / 0.70 |
| [marketing-psychology](https://github.com/nexu-io/open-design/blob/HEAD/skills/marketing-psychology/SKILL.md) | top | 642 | 0.45 [0.16, 0.78] | not run | no_lift | 0.40 / 0.50 |
| [doppler-marketing-automation-automation](https://github.com/ComposioHQ/awesome-claude-skills/blob/HEAD/composio-skills/doppler-marketing-automation-automation/SKILL.md) | top | 1477 | 0.42 [0.14, 0.76] | not run | no_lift | 0.20 / 0.65 |
| [crafting-positioning](https://github.com/GTM-Strategist/gtm-strategist-skills/blob/HEAD/.claude/skills/crafting-positioning/SKILL.md) | long_tail | 119697 | 0.40 [0.13, 0.74] | not run | no_lift | 0.30 / 0.50 |

## Copywriting

| skill | stratum | atlas rank | vs no skill [CI] | vs placebo [CI] | status | per judge (vs no skill) |
|---|---|---|---|---|---|---|
| [brand-voice](https://github.com/affaan-m/ECC/blob/HEAD/docs/ja-JP/skills/brand-voice/SKILL.md) | top | 123 | 0.75 [0.39, 0.94] | 0.82 [0.46, 0.97] | no_lift | 0.90 / 0.60 |
| [sovereign-brand-voice-writer](https://github.com/dvcrn/openclaw-skills-marketplace/blob/HEAD/plugins/ryudi84--sovereign-brand-voice-writer/skills/sovereign-brand-voice-writer/SKILL.md) | long_tail | 243542 | 0.75 [0.39, 0.94] | 0.80 [0.44, 0.96] | no_lift | 0.80 / 0.70 |
| [copywriting-psychologist](https://github.com/sickn33/agentic-awesome-skills/blob/HEAD/plugins/agentic-awesome-skills/skills/copywriting-psychologist/SKILL.md) | top | 3771 | 0.70 [0.34, 0.92] | 0.65 [0.30, 0.90] | no_lift | 0.70 / 0.70 |
| [lean-high-performance-copywriter](https://github.com/LisandroCacciatore/lisandro-sport-performance/blob/HEAD/_agent/skills/lean-high-performance-copywriter/SKILL.md) | long_tail | 732810 | 0.60 [0.26, 0.87] | not run | no_lift | 0.60 / 0.60 |
| [brand-voice-enforcement](https://github.com/anthropics/knowledge-work-plugins/blob/HEAD/partner-built/brand-voice/skills/brand-voice-enforcement/SKILL.md) | top | 7178 | 0.60 [0.26, 0.87] | not run | no_lift | 0.60 / 0.60 |
| [copywriting-converter](https://github.com/codejunkie99/prompt-skills/blob/HEAD/writing/copywriting-converter/SKILL.md) | long_tail | 285534 | 0.55 [0.22, 0.84] | not run | no_lift | 0.50 / 0.60 |
| [copywriting](https://github.com/nexu-io/open-design/blob/HEAD/skills/copywriting/SKILL.md) | top | 626 | 0.45 [0.16, 0.78] | not run | no_lift | 0.60 / 0.30 |
| [brand-voice-consistency](https://github.com/luongnv89/claude-howto/blob/HEAD/zh/03-skills/brand-voice/SKILL.md) | top | 4203 | 0.25 [0.06, 0.61] | not run | no_lift | 0.30 / 0.20 |

## Data analysis

| skill | stratum | atlas rank | vs no skill [CI] | vs placebo [CI] | status | per judge (vs no skill) |
|---|---|---|---|---|---|---|
| [analytics-product](https://github.com/sickn33/agentic-awesome-skills/blob/HEAD/plugins/agentic-awesome-skills/skills/analytics-product/SKILL.md) | top | 2862 | 0.85 [0.49, 0.98] | 0.80 [0.44, 0.96] | no_lift | 0.90 / 0.80 |
| [analytics-events](https://github.com/metabase/metabase/blob/HEAD/.claude/skills/analytics-events/SKILL.md) | top | 2076 | 0.72 [0.36, 0.94] | 0.47 [0.17, 0.79] | no_lift | 0.90 / 0.55 |
| [analytics](https://github.com/getsentry/sentry/blob/HEAD/.agents/skills/analytics/SKILL.md) | top | 2266 | 0.70 [0.34, 0.92] | 0.50 [0.19, 0.81] | no_lift | 0.70 / 0.70 |
| [fabric-analytics](https://github.com/jnPiyush/AgentX/blob/HEAD/.github/skills/data/fabric-analytics/SKILL.md) | long_tail | 340947 | 0.65 [0.30, 0.90] | not run | no_lift | 0.70 / 0.60 |
| [pm-data-analysis](https://github.com/akhil08agrawal/product-management-skills/blob/HEAD/.claude/skills/pm-data-analysis/SKILL.md) | long_tail | 709016 | 0.62 [0.28, 0.89] | not run | no_lift | 0.50 / 0.75 |
| [data-an-statistical-tester](https://github.com/JaviSandman/atlas-lite/blob/HEAD/.github/skills/data-an-statistical-tester/SKILL.md) | long_tail | 1052467 | 0.60 [0.26, 0.87] | not run | no_lift | 0.60 / 0.60 |
| [analytics-tracking](https://github.com/sickn33/agentic-awesome-skills/blob/HEAD/plugins/agentic-awesome-skills/skills/analytics-tracking/SKILL.md) | top | 2372 | 0.60 [0.26, 0.87] | not run | no_lift | 0.60 / 0.60 |
| [apify-content-analytics](https://github.com/sickn33/agentic-awesome-skills/blob/HEAD/plugins/agentic-awesome-skills-claude/skills/apify-content-analytics/SKILL.md) | top | 2995 | 0.45 [0.16, 0.78] | not run | no_lift | 0.60 / 0.30 |

## Slop: skills measured to make the agent's work worse (tier `slop`, interval entirely below 0.5)

- none at this sample size

## Judge reliability

- Judge agreement (win/tie/loss per skill×task): {"judges": ["qwen/qwen4-max", "z-ai/glm-5.4"], "n": 200, "raw_agreement": 0.595, "cohen_kappa": 0.307}
- Position consistency: {"pairs": 400, "consistent": 0.75, "first_position_win_share": 0.578}
- Correlation of (with-skill length / without-skill length) with task score: 0.33
- Valid judgments 999, unparseable 0

## Spend

- Total: {"calls": 1576, "prompt_tokens": 9113440, "completion_tokens": 2026225, "cost_usd": 16.9978}
- deepseek/deepseek-v4.1-flash-1017: {"calls": 275, "prompt_tokens": 453858, "completion_tokens": 896510, "cost_usd": 0.5053}
- z-ai/glm-5.4: {"calls": 650, "prompt_tokens": 4103186, "completion_tokens": 101882, "cost_usd": 6.1609}
- qwen/qwen4-max: {"calls": 651, "prompt_tokens": 4556396, "completion_tokens": 1027833, "cost_usd": 10.3316}
