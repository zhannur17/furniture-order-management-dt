"""DIP-28. Measure statement coverage independently from wall-clock assertions.

From backend/ run the normal suite, then python tests/coverage_core.py.
The external HTTP class has its own isolated process in tests/run_http.py.
"""
from pathlib import Path
import sys
import unittest

import coverage

ROOT = Path(__file__).resolve().parents[1]
TIMED = {
    "test_explicit_test_inventory_enables_schedule_but_never_multiplies_resources",
    "test_fixed_seed_reproduces_the_full_forecast_distribution",
    "test_thousand_chairs_have_a_conditional_full_completion_date",
    "test_over_one_thousand_jobs_finish_with_finite_shared_batches",
}


def collect(tests):
    for test in tests:
        if isinstance(test, unittest.TestSuite):
            yield from collect(test)
        elif test.id().split(".")[-1] not in TIMED and "test_order_api." not in test.id():
            yield test


if __name__ == "__main__":
    if Path.cwd() != ROOT:
        raise SystemExit("Run from backend/")
    sys.path.insert(0, str(ROOT))
    cov = coverage.Coverage(source=["app"], data_file=None, config_file=False)
    with cov.collect():
        suite = unittest.defaultTestLoader.discover("tests")
        result = unittest.TextTestRunner().run(unittest.TestSuite(collect(suite)))
    if not result.wasSuccessful():
        raise SystemExit(1)
    report = ROOT.parent/"docs/verification/backend-coverage.txt"
    report.parent.mkdir(exist_ok=True, parents=True)
    with report.open("w", encoding="utf8", newline="\n") as f:
        print(f"coverage.py {coverage.__version__} | {result.testsRun} tests | source=app", file=f)
        print("Separate uninstrumented checks: four timing tests and the HTTP class.", file=f)
        percent = cov.report(file=f, precision=2)
    print(report.read_text(encoding="utf8"))
    if percent < 70:
        raise SystemExit("Below NFR-05 coverage threshold")
