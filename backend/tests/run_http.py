"""Run the real HTTP tests on an isolated API process with an explicit test inventory."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
from capacity_fixture import documented_test_resources


@contextmanager
def isolated_folder():
    # Windows may briefly retain a handle to the SQLite journal after the
    # child exits. Retry only cleanup of the temporary directory we created.
    folder = tempfile.TemporaryDirectory()
    try:
        yield folder.name
    finally:
        for attempt in range(21):
            try:
                folder.cleanup()
                break
            except PermissionError:
                if os.name != "nt" or attempt == 20:
                    raise
                time.sleep(0.25)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--benchmark", action="store_true",
                        help="Measure 200 separate unconfirmed chair quotes plus a 1,000-chair stress request")
    parser.add_argument("--postgres", action="store_true",
                        help="Use a new empty PostgreSQL database at TEST_DATABASE_URL instead of temporary SQLite")
    args = parser.parse_args()
    with isolated_folder() as folder:
        tmp = Path(folder)
        url = "sqlite:///" + (tmp / "orders.sqlite3").as_posix()
        if args.postgres:
            from sqlalchemy import create_engine, inspect
            url = os.environ.get("TEST_DATABASE_URL", "")
            if not url.startswith("postgresql+psycopg://"):
                parser.error("Set TEST_DATABASE_URL to a disposable postgresql+psycopg:// database.")
            engine = create_engine(url)
            try:
                if inspect(engine).get_table_names():
                    parser.error("The test database must be empty.")
            finally:
                engine.dispose()
        profile = tmp / "test-inventory.json"
        profile.write_text(json.dumps(documented_test_resources()), encoding="utf8")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        base = f"http://127.0.0.1:{port}"
        env = dict(os.environ, DATABASE_URL=url, SYLVA_FACTORY_RESOURCES_FILE=str(profile), TEST_API_URL=base)
        api = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
                                "--port", str(port), "--log-level", "warning"], cwd=BACKEND, env=env)
        try:
            deadline = time.monotonic() + 30
            while True:
                if api.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("Isolated API failed to start.")
                try:
                    with urlopen(base + "/health", timeout=1) as response:
                        if json.load(response)["status"] == "ok":
                            break
                except OSError:
                    time.sleep(0.1)
            if args.benchmark:
                from quote_benchmark import benchmark
                print(json.dumps(benchmark(base), indent=2))
            else:
                subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests",
                                "-p", "test_order_api.py", "-v"], cwd=BACKEND, env=env, check=True)
        finally:
            if api.poll() is None:
                api.terminate()
            api.wait(timeout=10)


if __name__ == "__main__":
    main()
