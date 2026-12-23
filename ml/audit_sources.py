"""Recheck measurement lineage and screen external logs. No source joins by date."""
import argparse
import csv
import hashlib
import json
import string
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from statistics import median
from xml.etree import ElementTree
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_cycles(workbook):
    with ZipFile(workbook) as archive:
        sheet = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
        strings = ["".join(t.text or "" for t in node.iterfind(".//{*}t"))
                   for node in ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))]
        cells = {node.attrib["r"]: node.findtext("{*}v") for node in sheet.iterfind(".//{*}c")}
    columns = list(string.ascii_uppercase[1:]) + ["A" + x for x in string.ascii_uppercase[:8]]
    src = {(strings[int(cells[f"A{n}"])].strip().lower(), i): float(cells[f"{col}{n}"])
           for n in range(21, 28) for i, col in enumerate(columns, start=1)}
    pairs = read_csv(ROOT / "data/lead_time_pairs.csv")
    observed = {(r["operation"], int(r["sample_id"])): float(r["before_minutes_per_unit"]) for r in pairs}
    if len(pairs) != 231 or len(src) != 231 or observed != src:
        raise ValueError("The original per-unit and extracted samples differ")
    return {"sha256": sha(workbook), "exact_matches": len(src), "range": "Lead_Time_Paired Data!B21:AH27"}


def audit_log(path):
    rows = read_csv(path)
    by_line, by_id, by_order = defaultdict(list), defaultdict(set), defaultdict(set)
    operations = Counter()
    for r in rows:
        key = (r["Order No."].strip(), r["Item"].strip().lower(), r["Sales order"].strip())
        stage = r["Department"].strip().lower().replace(" ", "")
        stage = {"machine": "cut", "machinecarpentry": "cut", "control&packing": "pack"}.get(stage, stage)
        operations[stage] += 1
        by_line[key].append((stage, datetime.strptime(r["Posting Date"], "%m/%d/%Y").date(), float(r["Quantity"])))
        by_id[key[0]].add(key)
        by_order[key[2]].add(key)
    excluded, eligible, chair_rows = Counter(), set(), []
    for key, events in by_line.items():
        dates = defaultdict(list)
        for stage, day, _ in events:
            dates[stage].append(day)
        if any(s not in dates for s in ("cut", "painting", "pack")):
            excluded["missing_stage"] += 1
            continue
        first, last = min(dates["cut"]), max(dates["pack"])
        quantities = {v for _, _, v in events}
        if first >= last or min(dates["painting"]) < first or max(d for _, d, _ in events) > last:
            excluded["chronology"] += 1
        elif len(by_id[key[0]]) != 1 or not key[2].startswith(("SSO-", "SOJ-")):
            excluded["ambiguous_or_internal"] += 1
        elif len(quantities) != 1 or next(iter(quantities)) <= 0:
            excluded["inconsistent_or_nonpositive_quantity"] += 1
        else:
            eligible.add(key)
            if "chair" in key[1]:
                chair_rows.append({"item": key[1], "source_quantity": next(iter(quantities)),
                                   "first_machining_post": first.isoformat(), "last_packing_post": last.isoformat(),
                                   "posting_gap_days": (last - first).days, "upholstery": "upholstery" in dates})
    if sum(excluded.values()) + len(eligible) != len(by_line):
        raise RuntimeError("Unaccounted production lines")
    return {"sha256": sha(path), "events": len(rows), "distinct_rows": len({tuple(r.values()) for r in rows}),
            "operations": dict(operations), "production_lines": len(by_line), "excluded": dict(excluded),
            "stable_line_posting_paths": len(eligible), "sales_order_values": len(by_order),
            "sales_orders_with_all_observed_lines_passing": sum(lines <= eligible for lines in by_order.values()),
            "chair_posting_paths": chair_rows,
            "median_chair_posting_gap_days": median(r["posting_gap_days"] for r in chair_rows) if chair_rows else None,
            "use": "Screening only. Posting dates cannot verify order release or actual final packing."}


def audit_mto(folder):
    demand = {r["Product"]: int(r["Demand (units)"]) for r in read_csv(folder / "Orders_Packing.csv")}
    records = read_csv(folder / "Actual_Sequence.csv")
    return {"products": [{"product": r["Product"], "units": demand[r["Product"]],
                          "completion_workday": round(float(r["Recorded completion (working day)"]), 2)}
                         for r in records if r["Product"]],
            "use": "Anonymous products from one shared planning origin. No per-order elapsed time or chair ID."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("research_folder", type=Path)
    args = parser.parse_args()
    result = {"zenodo_18778397": verify_cycles(args.workbook),
              "production_timing": {name: audit_log(args.research_folder / "production-timing" / name)
                                    for name in ("data actual time work 2023.csv", "production_timing.csv")},
              "zenodo_24267310": audit_mto(args.research_folder / "mto-scheduling")}
    result["chair_posting_paths_with_quantity_100"] = sum(
        row["source_quantity"] == 100 for log in result["production_timing"].values()
        for row in log["chair_posting_paths"]
    )
    (ROOT / "models/source_audit.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    for name, audit in result["production_timing"].items():
        print(name, {key: val for key, val in audit.items() if key not in ("sha256", "operations", "chair_posting_paths")})
        print(len(audit["chair_posting_paths"]), "chair paths")
