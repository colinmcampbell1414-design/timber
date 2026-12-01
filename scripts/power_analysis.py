"""Power analysis for the field check and the storm check (simulation, no real data needed).

    python scripts/power_analysis.py      prints the tables used in docs/power_analysis.md

1. Blind field check, 30 high + 30 low trees: how often does Fisher's exact test (two-sided, as in
   terrain/validation.fisher_2x2) give p <= 0.05, for different defect rates?
2. Storm check: how many damaged trees are needed before the 95% bootstrap confidence interval of the
   AUC (terrain/validation.bootstrap_auc) leaves out 0.5 most of the time, if the true AUC is 0.70?
The defect rates are ASSUMPTIONS to explore, not measurements.
"""

import sys
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from terrain import validation  # noqa: E402

SEED, ALPHA = 42, 0.05


def fisher_power(rate_low, rate_high, n=30, sims=2000, seed=SEED):
    """Share of simulated field checks where Fisher's test is significant (p <= 0.05)."""
    rng = np.random.default_rng(seed)
    hits = 0
    for _ in range(sims):
        hi, lo = rng.binomial(n, rate_high), rng.binomial(n, rate_low)  # defective trees found in each group
        hits += validation.fisher_2x2(hi, n - hi, lo, n - lo) <= ALPHA
    return hits / sims


def auc_ci_excludes_half(n_damaged, true_auc=0.70, n_undamaged=1000, sims=200, n_boot=300, seed=SEED):
    """Share of simulated storms where the bootstrap 95% CI of the AUC is entirely above 0.5.

    Scores: undamaged trees ~ Normal(0, 1), damaged ~ Normal(d, 1). For two normal curves with the same spread,
    AUC = Phi(d / sqrt(2)), so d = sqrt(2) * Phi^-1(AUC) (d = 0.74 for AUC 0.70). 1000 undamaged trees stand in for
    the forest (the CI width depends mostly on the smaller group, the damaged trees)."""
    rng = np.random.default_rng(seed)
    d = np.sqrt(2) * stats.norm.ppf(true_auc)
    hits = 0
    for i in range(sims):
        score = np.concatenate([rng.normal(d, 1, n_damaged), rng.normal(0, 1, n_undamaged)])
        outcome = np.r_[np.ones(n_damaged, bool), np.zeros(n_undamaged, bool)]
        _, low, _ = validation.bootstrap_auc(score, outcome, n_boot, seed + i)
        hits += low > 0.5
    return hits / sims


def main():
    print("1. Fisher power, 30 high + 30 low trees (two-sided, alpha 0.05)")
    print("defect rate low | high | ratio | power")
    for low in (0.10, 0.20, 0.30):
        for ratio in (1.5, 2.0, 3.0):
            high = min(low * ratio, 1.0)
            print(f"{low:.2f} | {high:.2f} | {ratio:g} | {fisher_power(low, high):.2f}")
    print("Trees per group needed for 80% power at low 0.20, high 0.40 (ratio 2):")
    for n in (30, 45, 60, 80, 100):
        print(f"  n = {n}: power {fisher_power(0.20, 0.40, n):.2f}")
    print("\n2. Storm check: true AUC 0.70; share of storms whose 95% CI excludes 0.5")
    for n in (5, 10, 15, 20, 30, 40, 60):
        print(f"damaged trees {n}: {auc_ci_excludes_half(n):.2f}")


if __name__ == "__main__":
    main()
