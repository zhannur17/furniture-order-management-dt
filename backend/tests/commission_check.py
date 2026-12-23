"""DIP-21. Reproducible engine checks, separate from HTTP and real-order validation."""
import csv
from math import ceil
from pathlib import Path
from time import perf_counter

from scipy.stats import binom
from replay_workshop import (ForecastTrials, OrderInput, QUEUE, START, TABLE_START, TARGET, _jobs,
                             build_estimate, cycle_durations, reference_profile, tables)
from test_catalog_workload import PRODUCTS, catalog_item

OUT = Path(__file__).resolve().parents[2] / "docs" / "verification"


def check(kind, item, when):
    order = OrderInput(customer={"name": "Verification"}, items=[item], requested_date="2099-01-01")
    start = perf_counter()
    e, _ = build_estimate(order, QUEUE, when, resources=reference_profile())
    elapsed = perf_counter() - start
    sim = e.simulation
    assert sim.runs == 200 and sim.p80_rank == 160 and sum(sim.completion_counts.values()) == 200
    assert sum(r["station"] == "packing" for r in e.timeline) == item["quantity"]
    assert e.p80 == e.scheduled_completion.date()
    return dict(product=kind, quantity=item["quantity"], snapshot=when.isoformat(), orders_ahead=len(QUEUE),
                runs=sim.runs, p80=e.p80, lower95=sim.p80_interval_times[0], upper95=sim.p80_interval_times[1],
                width_hours=round(sim.p80_interval_hours, 5), under_half_day=sim.precision_target_met,
                engine_seconds=round(elapsed, 4))


def convergence(kind, item, when, independent=False):
    config = reference_profile()
    minutes, model = cycle_durations()
    jobs = _jobs([item], QUEUE, when, minutes, 0, config)
    trials = ForecastTrials(jobs, len(QUEUE), when, config, stage_cv=model["stage_cv"])
    # Fixed endpoints, no repeat-until-success. The follow-up is independent
    # of the 200 streams which selected the flagged catalog cases.
    offset = 10000 if independent else 0
    sizes = (200, 800, 3200, 6400) if independent else (50, 100, 200, 400, 800)
    values = []
    for n in sizes:
        values.extend(trials.score(offset + i)[0] for i in range(len(values), n))
        times = sorted(values)
        lo, hi = binom.ppf([.025, .975], n, .8).astype(int)
        l, h = times[lo-1], times[hi]
        span = (h - l).total_seconds()/3600
        yield dict(product=kind, quantity=item["quantity"], stream_offset=offset, runs=n,
                   p80=times[ceil(n*.8)-1].isoformat(), lower95=l.isoformat(), upper95=h.isoformat(),
                   width_hours=round(span, 5), under_half_day=span <= 12)


def save(name, rows):
    with (OUT/name).open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    catalog = [(k, catalog_item(k, quantity=q).model_dump(), START) for k in PRODUCTS for q in [1, 7, 25, 50]]
    grid = [check(*case) for case in catalog]
    save("catalog.csv", grid)
    flagged = [case for case, row in zip(catalog, grid, strict=True) if not row["under_half_day"]]
    print("Flagged at 200:", [(kind, item["quantity"]) for kind, item, _ in flagged], flush=True)
    examples = [("chair", TARGET, START), ("dining_table", tables().model_dump(), TABLE_START)]
    save("examples.csv", [check(*case) for case in examples]+[check("chair", dict(TARGET, quantity=1000), START)])
    rows = [r for case in examples for r in convergence(*case)]
    for case in flagged:
        rows.extend(convergence(*case, independent=True))
        print(rows[-1], flush=True)
    save("convergence.csv", rows)
