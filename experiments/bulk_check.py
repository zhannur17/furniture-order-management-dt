"""DIP-25 / DIP-33. Empty-queue transfer check for one large order."""
import json
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from emulator.independent import simulate

ROOT = Path(__file__).resolve().parents[1]


def bulk_check():
    fixture = json.loads((ROOT/"docs/workshop-replay.json").read_text(encoding="utf8"))
    item = fixture["chair_inputs"]
    assert item["quantity"] == 100 and item["finish"] == "painted"
    start = datetime.fromisoformat(fixture["empty_queue"]["start"])
    estimate = datetime.fromisoformat(fixture["empty_queue"]["last_pack"])
    order = {"id":"BULK-CHECK","item":item,"arrival":start}
    report = {"scope":"One 100-chair order. Empty queues. Simulated outcomes only.",
              "start":str(start), "hold_hours":item["coating_min_drying_hours"],
              "deployed_empty_queue_p80":estimate.isoformat(), "first_seed":2026122300}
    for disturbance in ("normal","high"):
        finished = []
        counts = Counter()
        for i in range(200):
            out = simulate([order], seed=report["first_seed"]+i, disturbance=disturbance)[order["id"]]
            assert len(out["units"]) == 100
            for path in out["units"]:
                assert [s["stage"] for s in path[-3:]] == ["painting","drying","packing"]
                assert path[-1]["start"] >= path[-2]["start"] + timedelta(hours=report["hold_hours"])
            assert out["finish"] == max(path[-1]["finish"] for path in out["units"])
            counts.update(out["counts"])
            finished.append(out["finish"].date())
        finished.sort()
        report[disturbance] = {
            "trials":len(finished), "p50":str(finished[99]), "p80":str(finished[159]),
            "p90":str(finished[179]), "p80_calendar_days":(finished[159]-start.date()).days,
            "finished_by_twin_date":sum(day <= estimate.date() for day in finished),
            "packing_dates":dict(sorted(Counter(map(str,finished)).items())),
            "events":dict(counts)}
    return report


if __name__=="__main__":
    evidence = bulk_check()
    data = json.dumps(evidence,indent=2)
    (ROOT/"docs/verification/bulk-transfer.json").write_text(data+"\n",encoding="utf8",newline="\n")
    print(data)
