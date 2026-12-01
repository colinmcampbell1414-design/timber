# Power analysis: are the field check and the storm check big enough?

"Power" = the chance a test finds a real difference when it is there. 80% is the usual goal.
All numbers come from simulation: `python scripts/power_analysis.py` (seed 42; 2000 simulated field checks
per row, 200 simulated storms per row). The defect rates below are **assumptions to explore, not
measurements**: we don't know the real rates until the field check is done.

## 1. Blind field check: 30 high + 30 low trees, Fisher's exact test (two-sided, p <= 0.05)
| defect rate, low group | defect rate, high group | ratio | power |
|---|---|---|---|
| 0.10 | 0.15 | 1.5 | 0.03 |
| 0.10 | 0.20 | 2 | 0.10 |
| 0.10 | 0.30 | 3 | 0.37 |
| 0.20 | 0.30 | 1.5 | 0.10 |
| 0.20 | 0.40 | 2 | 0.29 |
| 0.20 | 0.60 | 3 | 0.85 |
| 0.30 | 0.45 | 1.5 | 0.15 |
| 0.30 | 0.60 | 2 | 0.56 |
| 0.30 | 0.90 | 3 | 1.00 |

Trees per group needed for 80% power if the rates are 0.20 vs 0.40 (exactly the design target, ratio 2):
30 → 0.29, 45 → 0.46, 60 → 0.61, 80 → 0.74, **100 → 0.85**.

**What it means, plainly:** with 30 + 30 trees, Fisher's test will usually NOT reach p <= 0.05 even if the app
works exactly as well as the design target (ratio 2). It only becomes likely if the difference is big (ratio 3 or
more) or defects are common. So:
- A non-significant Fisher p with 30 + 30 is **not** evidence that the app fails. Report the ratio and its counts
  next to the p-value; the defect-rate ratio criterion (>= 2.0) is the more useful number at this size.
- If there is time, check more trees: about 100 per group would be needed for 80% power at ratio 2
  (the packet's 30 + 30 is the spec's size; the app can export 100 per group).

## 2. Storm check: how many damaged trees for the AUC?
If the true AUC is 0.70 (the design target), how often does the 95% bootstrap confidence interval leave out
0.5 ("better than a coin flip")? Model: scores of damaged and undamaged trees are two bell curves with the same
spread, shifted so that AUC = 0.70; 1000 undamaged trees.

| damaged trees | CI excludes 0.5 |
|---|---|
| 5 | 0.39 |
| 10 | 0.64 |
| 15 | 0.78 |
| **20** | **0.92** |
| 30 | 0.98 |
| 40 | 0.99 |
| 60 | 1.00 |

**About 15-20 damaged trees** (fallen or snapped, "uncertain" excluded) are needed before one storm can show
AUC 0.70 is better than chance with 80-90% reliability. With fewer than 10 the app already shows counts and a
small-sample warning instead of leaning on p-values (Phase 7 rule). One ordinary storm in a 67 ha woods may
damage fewer than that, so **pool several storms** (the app pools them in results/storms/pooled_results.json).

Limits: the simulation assumes bell-shaped scores and independent trees; real damage often comes in clusters
(one gust knocks down neighbors), which makes the true uncertainty larger than shown here.
