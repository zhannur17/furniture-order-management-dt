"""DIP-34. Offline timing diagnostic only. No model, database or API writes."""
import argparse
from collections import defaultdict
import csv
from dataclasses import dataclass
from datetime import date, datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import fmean
from zoneinfo import ZoneInfo


ZONE = ZoneInfo("Asia/Almaty")
SYNTHETIC = ("scenario", "replication", "order_id", "position", "accepted", "queued_orders",
             "item", "actual_date", "mean", "p80", "p90", "interval_days")
VERIFIED = ("order_id", "forecast_version", "issued_at", "confirmed_at", "started_at",
            "packed_at", "verified_at", "p80", "origin")
SCENARIOS = {f"{load}_{level}" for load in ("low", "medium", "high") for level in ("normal", "high")}


@dataclass(frozen=True)
class Case:
    group: str
    packed: date
    dates: dict[str, date]


def require(test, message):
    if not test:
        raise ValueError(message)


def records(path, fields):
    with path.open(encoding="utf-8-sig", newline="") as fp:
        reader = csv.DictReader(fp, strict=True)
        require(reader.fieldnames == list(fields), "Expected this exact CSV header: " + ",".join(fields))
        for row in reader:
            require(None not in row and all(s and s.strip() == s for s in row.values()),
                    f"Unexpected, missing or padded field on line {reader.line_num}")
            yield row


def stamp(raw):
    require(re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)", raw),
            "Use ISO timestamps with seconds and explicit UTC offsets.")
    return datetime.fromisoformat(raw).astimezone(ZONE)


def day(raw, issued):
    value = date.fromisoformat(raw)
    require(value.isoformat() == raw and issued.date() <= value, "Invalid date or date before issuance")
    return value


def synthetic(path):
    calibration, holdout = [], []
    seen, paired, positions = set(), {}, defaultdict(set)
    for row in records(path, SYNTHETIC):
        scenario, rep, oid = row["scenario"], int(row["replication"]), row["order_id"]
        pos = int(row["position"])
        require(scenario in SCENARIOS and 1 <= rep <= 30 and 1 <= pos <= 200
                and re.fullmatch(r"SYN-\d+-\d+", oid), "Unexpected study identifier or position")
        require((scenario, oid) not in seen and pos not in positions[scenario, rep], "Duplicate order or position")
        seen.add((scenario, oid))
        positions[scenario, rep].add(pos)
        # Disturbance pairs can share an order, but it must stay on one side of the split.
        pair = (scenario.split("_")[0], rep, pos, row["accepted"], row["item"])
        require(paired.setdefault(oid, pair) == pair, "Unmatched order or overlap between replications")
        accepted = stamp(row["accepted"])
        dates = {key: day(row[key], accepted) for key in ("mean", "p80", "p90")}
        require(dates["p80"] <= dates["p90"], "P90 earlier than P80")
        case = Case(scenario, day(row["actual_date"], accepted), dates)
        (calibration if rep <= 15 else holdout).append(case)
    require(len(seen) == 2 * len(paired) and len(positions) == 6 * 30, "Need all paired 6 x 30 streams")
    plan = positions["low_normal", 1]
    require(plan == set(range(10, 201, 20)) or plan == set(range(1, 201)), "Unrecognised sampling plan")
    require(all(p == plan for p in positions.values()), "Unequal order positions across streams")
    return calibration, holdout, {
        "source": "independent_emulator", "synthetic": True,
        "split": "replications 1-15 for calibration and 16-30 for evaluation in all six scenarios",
        "orders_per_stream": len(plan), "eligible_for_customer_promises": False,
        "input_sha256": sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
    }


def verified(path, cutoff, *, now=None):
    boundary = stamp(cutoff)
    now = now or datetime.now(timezone.utc)
    require(now.tzinfo is not None and boundary < now, "Use a past cutoff with an explicit timezone")
    calibration, holdout = [], []
    seen, versions = set(), set()
    pending = 0
    for row in records(path, VERIFIED):
        oid = row["order_id"]
        require(row["origin"] == "verified_factory" and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", oid)
                and not oid.lower().startswith(("syn-", "demo-", "test-")), "Use an approved factory export only")
        require(oid not in seen, "More than one frozen quote for the same order")
        seen.add(oid)
        versions.add(row["forecast_version"])
        require(len(versions) == 1 and re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", row["forecast_version"]),
                "Use one named forecast version per file")
        issued, confirmed, started, packed, checked = [stamp(row[k]) for k in VERIFIED[2:7]]
        require(issued <= confirmed <= started < packed <= checked <= now,
                "Need issuance <= confirmation <= start < final packing <= verification <= now")
        case = Case("factory", packed.date(), {"p80": day(row["p80"], issued)})
        if checked <= boundary:
            calibration.append(case)
        elif issued > boundary:
            holdout.append(case)
        else:
            pending += 1
    require(calibration and holdout, "Need verified pre-cutoff history and new post-cutoff quotes")
    return calibration, holdout, {
        "source": "analyst_attested_factory_export", "synthetic": False, "forecast_version": versions.pop(),
        "split": "verification at or before cutoff for calibration and new quotes after cutoff for evaluation",
        "cutoff": boundary.isoformat(), "cross_cutoff_orders_excluded": pending,
        "eligible_for_customer_promises": False,
    }


def score(cases, key, buffer=0):
    errors = [(c.packed - c.dates[key]).days - buffer for c in cases]
    share = fmean(value <= 0 for value in errors)
    measures = {"n": len(errors), "on_time_share": share, "mae_calendar_days": fmean(map(abs, errors)),
                "signed_lateness_days": fmean(errors)}
    if key in {"p80", "p90"}:
        measures["coverage_minus_nominal"] = share - {"p80": .8, "p90": .9}[key]
    if key == "p80":
        measures["pinball_loss_80"] = fmean(max(.8 * x, -.2 * x) for x in errors)
    return measures


def evaluate(calibration, holdout, metadata):
    # Nearest empirical rank. No labels, load classes or scenario IDs from
    # the holdout contribute to this single buffer.
    residuals = sorted((c.packed - c.dates["p80"]).days for c in calibration)
    rank = (4 * len(residuals) + 4) // 5
    buffer = max(0, residuals[rank-1])
    groups = {"overall": holdout}
    if metadata["synthetic"]:
        groups.update({s: [c for c in holdout if c.group == s] for s in sorted(SCENARIOS)})
    results = {}
    for group, values in groups.items():
        raw = {key: score(values, key) for key in values[0].dates}
        results[group] = {**raw, "p80_plus_buffer": score(values, "p80", buffer)}
    return {**metadata, "training": False, "deployment_changed": False,
            "purpose": "Exploratory check of calendar-day cutoffs only. No coverage guarantee.",
            "calibration_rows": len(calibration), "evaluation_rows": len(holdout),
            "rank": rank, "buffer_calendar_days": buffer, "holdout_only": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--synthetic", type=Path, help="v4 inputs.csv")
    source.add_argument("--verified", type=Path, help="Reviewed order-level packing export")
    parser.add_argument("--cutoff", help="Mandatory ISO timestamp for verified exports")
    parser.add_argument("--output", type=Path, required=True, help="New JSON file")
    args = parser.parse_args()
    if (args.verified is not None) != (args.cutoff is not None):
        parser.error("--cutoff is required exactly when using --verified")
    try:
        split = synthetic(args.synthetic) if args.synthetic else verified(args.verified, args.cutoff)
        report = evaluate(*split)
        with args.output.open("x", encoding="utf8", newline="\n") as fp:
            json.dump(report, fp, indent=2, allow_nan=False)
            fp.write("\n")
    except (ValueError, OverflowError, OSError, csv.Error) as exc:
        parser.error(str(exc))
    print(args.output)


if __name__ == "__main__":
    main()
