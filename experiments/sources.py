"""DIP-24. Audit the ten processed source tables without touching the originals."""

import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean, stdev


DATA = Path(__file__).resolve().parents[1] / "data"
DOIS = {"zenodo": "10.5281/zenodo.18778397", "figshare": "10.6084/m9.figshare.14444609.v1",
        "mendeley": "10.17632/69wsz4p8n9.1"}
KEYS = {
    "simulation_inputs": ("workstation", "sample_id"),
    "lead_time_pairs": ("operation", "sample_id"),
    "setup_tasks": (),  # Ordered steps have no source ID. Repeated activities are legitimate.
    "defect_counts": ("cause",),
    "simulation_results": ("metric",),
    "capacityproduction": ("period",),
    "demand": ("period",),
    "current_cycle": ("operation_id",),
    "proposed_cycle": ("operation_id",),
    "oee_summary": ("metric",),
}
POSITIVE = {"period", "sample_id", "operation_id", "workers", "minimum_time", "takt",
            "time_minutes", "before_minutes_per_unit", "after_minutes_per_unit"}
# The source review established monthly planning periods. Older dictionaries
# label them only as periods, so use the reviewed units on either checkout.
MONTHLY = {"period": "month identifier", "workers": "aggregate workers",
           "parts": "source units/month", "capacity_production": "source units/worker/month",
           "demand": "source product units/month"}


def _records(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def _summary(values):
    return {"n": len(values), "min": min(values), "max": max(values),
            "mean": round(fmean(values), 6),
            "sample_sd": round(stdev(values), 6) if len(values) > 1 else None}


def _statistics(name, rows):
    if name in {"simulation_inputs", "lead_time_pairs"}:
        grouped = defaultdict(list)
        field = KEYS[name][0]
        for row in rows:
            grouped[row[field]].append(row)
        return {key: {column: _summary([r[column] for r in group])
                      for column in group[0] if column not in KEYS[name]}
                for key, group in grouped.items()}
    if name in {"simulation_results", "oee_summary"}:
        # Mixed units make even a column mean misleading here.
        return {r["metric"]: {k: v for k, v in r.items() if k != "metric"} for r in rows}
    if name == "defect_counts":
        return {k: sum(r[k] for r in rows) for k in rows[0] if k != "cause"}
    stats = {k: _summary([r[k] for r in rows]) for k, v in rows[0].items()
             if k not in KEYS[name] and isinstance(v, (float, int))}
    for key in ("minutes_before", "minutes_after", "minimum_time"):
        if key in stats:
            stats[key]["sum"] = round(math.fsum(r[key] for r in rows), 6)
    return stats


def _value(field, kind, raw):
    if not raw:
        raise ValueError("empty cell")
    if kind == "category":
        if raw == "-" and field not in ("method_before", "method_after"):
            raise ValueError("unexpected placeholder")
        return raw
    number = {"float": float, "integer": int}[kind](raw)
    if not math.isfinite(number) or (number < 0 and field != "difference_units_year"):
        raise ValueError("invalid range")
    if field in POSITIVE and number <= 0:
        raise ValueError("expected positive value")
    return number


def _check(name, row):
    if name == "capacityproduction":
        return math.isclose(row["capacity_production"], row["parts"] / row["workers"], rel_tol=1e-9)
    if name == "defect_counts":
        return row["before_units_year"] - row["after_units_year"] == row["difference_units_year"]
    if name == "simulation_results" and row["metric"].endswith(".Utilization"):
        return max(row["before_value"], row["after_value"]) <= 1
    if name == "oee_summary":
        return row["unit"] == "hours" or (row["unit"] == "%" and row["value"] <= 100)
    return True


def _table(path, manifest, dictionary):
    name = path.stem
    columns = [row["feature"] for row in dictionary]
    source = path.read_text(encoding="utf-8-sig")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        header = next(reader, [])
        records = [tuple(cell.strip() for cell in row) for row in reader]
    issues, valid, placeholders = {}, [], Counter()
    seen, keys, duplicates, collisions = set(), set(), [], []
    for line, raw in enumerate(records, 2):
        if raw in seen:
            duplicates.append(line)
        seen.add(raw)
        if len(raw) != len(columns):
            issues[line] = "wrong column count"
            continue
        record = {}
        for spec, value in zip(dictionary, raw):
            field = spec["feature"]
            if value == "-":
                placeholders[field] += 1
            try:
                record[field] = _value(field, spec["type"], value)
            except ValueError as exc:
                issues[line] = f"{field}: {exc}"
                break
        if line in issues:
            continue
        key = tuple(record[field] for field in KEYS[name])
        if key and key in keys:
            collisions.append(line)
        keys.add(key)
        if not _check(name, record):
            issues[line] = "inconsistent derived value or metric range"
        else:
            valid.append(record)
    blank = sum(row.count("") + max(0, len(columns) - len(row)) for row in records)
    matches = (header == columns and len(header) == int(manifest["columns"])
               and len(records) == int(manifest["rows"]) and blank == int(manifest["blank_cells"]))
    units = {row["feature"]: row["unit"] for row in dictionary if row["unit"]}
    if path.parent.name == "figshare":
        units = {field: MONTHLY[field] for field in columns}
    return {
        "sha256_utf8_lf": hashlib.sha256(source.encode("utf-8")).hexdigest(),
        "worksheet": manifest["source_sheet"], "cells": manifest["source_range"],
        "rows": len(records), "columns": len(header), "matches_manifest_and_header": matches,
        "blank_cells": blank, "placeholders": dict(placeholders), "invalid_rows": issues,
        "duplicate_rows": duplicates, "key": list(KEYS[name]), "duplicate_keys": collisions,
        "units": units, "statistics": _statistics(name, valid) if valid else {},
    }, valid


def audit(data=DATA):
    manifest = _records(data / "manifest.csv")
    dictionary = defaultdict(list)
    for line in _records(data / "data_dictionary.csv"):
        dictionary[line["file"]].append(line)
    files = {p.relative_to(data).as_posix() for p in (data / "processed").rglob("*.csv")}
    if (files != set(dictionary) or files != {line["file"] for line in manifest}
            or len(files) != len(manifest) or {Path(f).stem for f in files} != set(KEYS)):
        raise ValueError("Processed file inventory differs from the declared ten tables")
    tables, rows, counts = {}, {}, Counter()
    for spec in manifest:
        name = spec["file"]
        path = data / name
        tables[name], rows[path.stem] = _table(path, spec, dictionary[name])
        counts[path.parent.name] += tables[name]["rows"]
    checks = {
        "figshare_periods_1_to_40": all({r["period"] for r in rows[t]} == set(range(1, 41))
                                       for t in ("capacityproduction", "demand")),
        "locker_cycles_aligned": all({r["operation_id"] for r in rows[t]} == set(range(1, 9))
                                     for t in ("current_cycle", "proposed_cycle"))
        and {(r["operation_id"], r["description"]) for r in rows["current_cycle"]}
        == {(r["operation_id"], r["description"]) for r in rows["proposed_cycle"]},
    }
    for name, groups, size in (("simulation_inputs", 11, 38), ("lead_time_pairs", 7, 33)):
        series = defaultdict(set)
        for row in rows[name]:
            series[row[KEYS[name][0]]].add(row["sample_id"])
        checks[f"{name}_coverage"] = len(series) == groups and all(
            values == set(range(1, size + 1)) for values in series.values())
    checks["file_checks"] = all(
        t["matches_manifest_and_header"] and not (t["invalid_rows"] or t["duplicate_rows"]
                                                   or t["duplicate_keys"]) for t in tables.values())
    return {
        "status": "passed" if all(checks.values()) else "review required",
        "scope": "Processed CSV structure and selected consistency checks only. No customer orders.",
        "rows": sum(counts.values()), "rows_by_source": dict(counts),
        "source_dois": DOIS, "license_per_source": "CC BY 4.0 per data/processed/ATTRIBUTION.md",
        "checks": checks, "tables": tables,
    }


if __name__ == "__main__":
    result = audit()
    print(json.dumps(result, indent=2, allow_nan=False))
    raise SystemExit(0 if result["status"] == "passed" else 1)
