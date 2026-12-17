"""Compare relative processing variability against reserved equipment records."""

import json
from random import Random
from statistics import fmean

from scipy.stats import ks_2samp

from .factory import CALIBRATION_SIZE, PARAMETERS, _variation


def diagnostics(seed=20261217):
    """Exploratory two-sample KS checks, separate from the paired H1/H2 tests."""
    rows = []
    for stage, specification in PARAMETERS["stations"].items():
        devices = specification["devices"]
        if not devices:
            continue
        observed = []
        for device in devices:
            minutes = device["minutes"]
            scale = fmean(minutes[:CALIBRATION_SIZE])
            observed.extend(x / scale for x in minutes[CALIBRATION_SIZE:])
        rng = Random(f"{seed}:{stage}:service")
        simulated = [_variation(rng, PARAMETERS["stress"]["normal"]["cv"]) for _ in observed]
        result = ks_2samp(observed, simulated, alternative="two-sided", method="exact")
        rows.append({"stage": stage, "n_per_group": len(observed),
                     "ks_distance": float(result.statistic), "p_value": float(result.pvalue)})
    return {"seed": seed, "source": PARAMETERS["source"]["doi"],
            "measure": "Device service time relative to the first 19 measurements per machine",
            "scope": "Normal variation only. Ties and shared sources limit inference. "
                     "This does not validate order completion dates.",
            "checks": rows}


if __name__ == "__main__":
    print(json.dumps(diagnostics(), indent=2))
