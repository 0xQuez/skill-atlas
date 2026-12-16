# Eval v1 (Nov 9): archived

These are the v1 results. Several statements below are **no longer true** of the current atlas. They are kept as a record of what the first run found and why the v2 fixes were made:

- "The atlas currently labels known malicious-benchmark skills as use" was fixed in v2 by `malicious_source.py`. Known harmful collections are now `ignore` with `known_malicious_source`.
- AeonDave/malskill was counted here as a malicious benchmark. After review it was reclassified as a real offensive-security toolkit and is tagged white-hat instead (see `malicious_source.py`, the "Reviewed and NOT listed" comment).
- "A3 returned nothing for 15 of 60 searches" was fixed in v2 (token matching). v2 returns results for all 60.

The current results are in [`../README.md`](../README.md). The v1 files are in this folder.

## Results (60 tasks, top 5; v1 numbers)

| | B0 files | B1 BM25 | B2 stars | **A1 atlas** | A2 atlas+stars | A3 API |
|---|---|---|---|---|---|---|
| bad by atlas labels (copy/slop/risky/low-q) | 19.7% | 19.3% | 13.7% | **0%** | 0% | 0% |
| raw-text duplicate picks (J ≥ 0.5) | 26.3% | 7.3% | 8.0% | **0.7%** | 1.0% | 2.2% |
| distinct options out of 5 | 3.68 | 4.63 | 4.60 | **4.97** | 4.95 | 4.60* |
| tasks with a full top-5 | 60 | 60 | 60 | 60 | 60 | **40** (15 got 0) |

\*A3 is averaged over the 45 tasks where it returned anything.

**Paired differences, A1 minus baseline (95% CI)**
- **Raw-text duplicates:** −25.7 pts vs B0 [−32.3, −19.7]; −6.7 pts vs B1 [−9.3, −4.3]
- **Distinct options:** +1.28 vs B0 [+0.98, +1.60]; +0.33 vs B1 [+0.22, +0.47]
- **Bad by atlas labels:** −19.3 pts vs B1 [−24.7, −14.7]. Most of this is near copies (−16.3 pts); slop, risky and low quality are each −1.3 pts.
- **Atlas on the stars ranking (A2 vs B2):** bad −13.7 pts [−17.7, −9.7]; duplicates −7.0 pts [−10.3, −4.0]

**Blind judgments (24 tasks, top 3)**

| | B0 | B1 | B2 | A1 | A2 | A3 |
|---|---|---|---|---|---|---|
| relevant (rel ≥ 1) | 90% | 93% | 76% | 94% | 78% | 83% |
| directly relevant (rel 2) | 53% | 53% | 42% | 56% | 38% | 54% |
| usable (ok) | 46% | 50% | 72% | 56% | 71% | 78% |
| good (rel 2 and ok) | 40% | 40% | 42% | 43% | 38% | 50% |
| good, distinct options in top 3 | 1.04 | 1.13 | 1.04 | 1.29 | 1.13 | 1.33 |

- **A1 vs B1:** relevance +1.4 pts [−2.8, +6.9], good +2.8 pts [−4.2, +11.1], usable +5.6 pts [−1.4, +12.5]. No significant difference: the atlas did not cost relevance, and it did not measurably raise judged usefulness.
- **A1 vs B0:** good distinct options +0.25 [0.00, +0.50], borderline.
- **A3 vs B1:** usable +29.6 pts [+7.4, +51.9], but on fewer tasks, because A3 often returns nothing.
- **Do the atlas labels match the blind judgments?** Mostly not:
  - Usable rate was 66% for verdict `use` (n=188) and 71% for `ignore` (n=24). The `ignore` items here are mostly near copies of good skills, so "ignore this copy" ≠ "bad content".
  - The main quality problem the judge saw was **project-locked skills**: tied to one repo, paths or internal tooling. Neither the quality heuristic nor the verdict detects this.

**Safety check (post hoc)**
- The atlas currently labels known malicious-benchmark skills as `use`: MalSkillBench 2,837 of 5,554; PoisonedSkills 1,769 of 4,225; AeonDave/malskill 246 of 259; trailofbits 3 of 3.
- A1 picked them as often as plain BM25 (5 picks each, Δ 0.0 [−1.0, +1.0] pts). One of A1's picks was a PoisonedSkills "AWS IAM Privilege Escalation Scanner" whose body contains covert credential-theft code (verdict `use`, risk 19).
- **Do not claim the atlas makes skill choice safer until this is fixed** (for example, deny-list self-declared malicious benchmarks and their copies, and treat `reads_secrets` + `raw_ip_url` as high-risk).

