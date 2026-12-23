"""DIP-25 independent workshop checks. Run as python -m emulator.validate_upc."""

import json
from hashlib import sha256
from random import Random
from statistics import fmean, stdev

from scipy.stats import ks_2samp

from .independent import COAT, PROFILE, PROFILE_PATH, SERVICE, multiplier


def diagnostics(seed=20261223):
    """Compare relative processing variability using the Appendix 8 sample split.

    The functional model uses published standard minutes, which contain
    information from all twelve samples. This diagnostic separately removes
    the mean with samples 1–6 and only tests relative variation in 7–12.
    """
    splits = PROFILE["seconds_for_diagnostic_only"]
    cv = PROFILE["stress"]["normal"]["cv"]
    rows = []
    observed_all, simulated_all = [], []
    for name, seconds in splits.items():
        rng = Random(f"upc-ks-v1:{seed}:{name}")
        centre = fmean(seconds[:6])
        observed = [v / centre for v in seconds[6:]]
        # Appendix 8 reports the active finishing tasks together.
        weights = [SERVICE[s[0]] for s in COAT] if name == "finishing" else [SERVICE[name]]
        simulated = [sum(t * multiplier(rng, cv) for t in weights) / sum(weights)
                     for _ in range(10000)]
        ks = ks_2samp(observed, simulated, alternative="two-sided", method="exact")
        observed_all.extend(observed)
        simulated_all.extend(simulated)
        rows.append(dict(operation=name, n_reference=6, n_observed=len(observed),
                         n_simulated=len(simulated), observed_cv=stdev(observed) / fmean(observed),
                         normal_cv=stdev(simulated) / fmean(simulated),
                         ks_distance=float(ks.statistic), p_value=float(ks.pvalue)))

    adjusted = 0
    for i, row in enumerate(sorted(rows, key=lambda r: r["p_value"])):
        adjusted = max(adjusted, min(1.0, (len(rows) - i) * row["p_value"]))
        row["p_holm"] = adjusted
    pooled = ks_2samp(observed_all, simulated_all, alternative="two-sided", method="exact")
    return dict(profile_sha256=sha256(PROFILE_PATH.read_bytes()).hexdigest(), seed=seed,
                source=PROFILE["source"]["url"], measure="Observed seconds / first-six operation mean",
                test="Exploratory two-sided two-sample KS, Holm across nine operation checks",
                checks=rows, pooled_descriptive=dict(n_observed=len(observed_all),
                    n_simulated=len(simulated_all), ks_distance=float(pooled.statistic),
                    p_unadjusted=float(pooled.pvalue)),
                limitations="Ties, six observations per operation, estimated reference means and "
                "possible cross-task dependence limit inference. Standard times use the published "
                "aggregates. This diagnostic tests service variation only, never complete dates.")


if __name__ == "__main__":
    print(json.dumps(diagnostics(), indent=2))
