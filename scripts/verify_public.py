"""Compare incremental replay and full rebuild on the entire downloaded cohort."""

import hashlib
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import duckdb
from pipeline.cli import build, save_json

DATABASE = ROOT / "runtime/warehouse.duckdb"


def fingerprint():
    with duckdb.connect(str(DATABASE), read_only=True) as connection:
        result = {}
        for table, order in [
            ("fct_requests", "request_id"),
            ("mart_service_month", "service_key,request_month"),
            ("mart_community", "community_code"),
        ]:
            row = connection.execute(
                f"select count(*),sha256(string_agg(sha256(to_json(t)),'' order by {order})) from analytics.{table} t"
            ).fetchone()
            result[table] = {"rows": row[0], "sha256": row[1]}
        return result


def main():
    build(DATABASE)
    baseline = fingerprint()
    start = time.perf_counter()
    build(DATABASE)
    incremental = fingerprint()
    replay_seconds = time.perf_counter() - start
    if baseline != incremental:
        raise AssertionError("Exact public snapshot replay changed analytical outputs")
    start = time.perf_counter()
    build(DATABASE, full_refresh=True)
    full = fingerprint()
    full_seconds = time.perf_counter() - start
    if incremental != full:
        raise AssertionError("Public incremental/full refresh mismatch")
    save_json(
        ROOT / "reports/public-rebuild-validation.json",
        {
            "result": "pass",
            "source_kind": "Actual complete downloaded2025 cohort",
            "fingerprints": full,
            "checks": [
                "Exact replay preserves fact grain",
                "Incremental and full refresh yield identical fact and mart fingerprints",
            ],
            "measured_local_seconds": {
                "incremental_replay_and_dbt": round(replay_seconds, 3),
                "full_refresh_and_dbt": round(full_seconds, 3),
            },
            "timing_note": "One local run including ingestion checks, dbt startup, transformations, tests and exports. Not a throughput benchmark or cloud cost claim.",
        },
    )
    print(json.dumps({"result": "pass", "fact_rows": full["fct_requests"]["rows"]}))


if __name__ == "__main__":
    main()
