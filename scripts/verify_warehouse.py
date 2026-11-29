"""Exercise genuine dbt incremental builds against deliberate source revisions."""

import csv
import hashlib
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import duckdb
from pipeline.cli import run_dbt, save_json
from pipeline.ingest import ingest
from pipeline.source import FIELDS


def write(path, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return path


def row(
    identifier,
    requested="2025-01-01T00:00:00",
    updated="2025-01-02T00:00:00",
    closed="",
    status="Open",
):
    return dict(
        zip(
            FIELDS,
            [
                identifier,
                requested,
                updated,
                closed,
                status,
                "Web",
                "Example service",
                "Example agency",
                "X",
                "Example community",
            ],
        )
    )


def snapshot(database):
    with duckdb.connect(str(database), read_only=True) as connection:
        values = connection.execute(
            "select * from analytics.fct_requests order by request_id"
        ).fetchall()
        marts = connection.execute(
            "select * from analytics.mart_service_month order by service_key,request_month"
        ).fetchall()
        return hashlib.sha256(repr((values, marts)).encode()).hexdigest()


def main():
    checks = []
    source_hashes = {
        str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in (ROOT / "data/raw").glob("*.csv.gz")
    }

    def check(name, condition):
        if not condition:
            raise AssertionError(name)
        checks.append({"check": name, "passed": True})

    with tempfile.TemporaryDirectory(prefix="warehouse-replay-") as directory:
        root = Path(directory)
        database = root / "test.duckdb"
        baseline = write(
            root / "baseline.csv",
            [
                row("A"),
                row(
                    "B",
                    closed="2025-01-20T00:00:00",
                    updated="2025-01-20T00:00:00",
                    status="Closed",
                ),
            ],
        )
        ingest(
            database,
            [baseline],
            observed_at="2026-01-10T00:00:00",
            label="TEST FIXTURE baseline",
        )
        first = run_dbt(database, report_as_of="2025-01-15T00:00:00")
        check(
            "Initial actual dbt build and contracts pass",
            all(x["status"] in ("success", "pass") for x in first),
        )
        with duckdb.connect(str(database), read_only=True) as connection:
            check(
                "Closure beyond report calendar date remains unknown",
                connection.execute(
                    "select known_30d_outcomes from analytics.mart_service_month"
                ).fetchone()[0]
                == 0,
            )
        run_dbt(database, report_as_of="2025-01-25T00:00:00")
        with duckdb.connect(str(database), read_only=True) as connection:
            check(
                "Young unchanged open request is not a known 30-day outcome",
                connection.execute(
                    "select known_30d_outcomes from analytics.mart_service_month"
                ).fetchone()[0]
                == 1,
            )
        run_dbt(database, report_as_of="2026-01-10T00:00:00")
        with duckdb.connect(str(database), read_only=True) as connection:
            check(
                "Unchanged open request ages using the common report clock",
                connection.execute(
                    "select known_30d_outcomes from analytics.mart_service_month"
                ).fetchone()[0]
                == 2,
            )
        before = snapshot(database)
        check(
            "Exact batch replay is a no-op",
            ingest(database, [baseline], observed_at="2026-01-10T00:00:00")["replayed"],
        )
        run_dbt(database)
        check(
            "No-op incremental model retains identical facts and marts",
            snapshot(database) == before,
        )
        delta = write(
            root / "delta.csv",
            [
                row(
                    "A",
                    updated="2025-02-15T00:00:00",
                    closed="2025-02-15T00:00:00",
                    status="Closed",
                ),
                row(
                    "C", requested="2025-01-01T00:00:00", updated="2025-01-01T00:00:00"
                ),
                row("B", updated="2025-01-10T00:00:00"),
                row("D", status="Closed"),
                row("E", status="Duplicate (Closed)", closed="2025-01-02T00:00:00"),
                row("F", closed="2025-01-02T00:00:00"),
            ],
        )
        result = ingest(
            database,
            [delta],
            observed_at="2026-01-11T00:00:00",
            label="TEST FIXTURE revisions, late arrivals, unknown outcomes",
        )
        check(
            "Only newer/new requests replace current versions",
            result["new_versions"] == 6 and result["changed_current"] == 5,
        )
        run_dbt(database)
        with duckdb.connect(str(database), read_only=True) as connection:
            facts = connection.execute(
                "select request_id,status,closure_days,outcome_quality from analytics.fct_requests order by request_id"
            ).fetchall()
            check(
                "Late old-source-time request reaches incremental fact",
                any(x[0] == "C" for x in facts),
            )
            check(
                "Older revision cannot reopen a closed request",
                next(x for x in facts if x[0] == "B")[1] == "Closed",
            )
            check(
                "New revision updates existing fact",
                next(x for x in facts if x[0] == "A")[2] == 45,
            )
            check(
                "Unknown closures never become zero-day closures",
                next(x for x in facts if x[0] == "D")[2] is None,
            )
            check(
                "Duplicate source statuses remain explicit unknown outcomes",
                next(x for x in facts if x[0] == "E")[3] == "unmapped_status",
            )
            check(
                "Open-with-close-date is not treated as successful closure",
                next(x for x in facts if x[0] == "F")[3] == "status_date_conflict",
            )
            metric = connection.execute(
                "select requests,known_30d_outcomes,closed_within_30d,all_requests_30d_lower_percent,all_requests_30d_upper_percent from analytics.mart_service_month"
            ).fetchone()
            check(
                "Outcome denominator and uncertainty bounds reconcile",
                metric == (6, 3, 1, 16.67, 66.67),
            )
        incremental = snapshot(database)
        run_dbt(database, full_refresh=True)
        check(
            "Incremental and full-refresh facts and marts are byte-identical",
            snapshot(database) == incremental,
        )
        check(
            "Fixture experiment preserves public source hashes",
            all(
                hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest
                for name, digest in source_hashes.items()
            ),
        )
    evidence = {
        "data_kind": "Deliberate tiny test fixtures only; not observed City revisions or production incidents.",
        "checks": checks,
        "checks_passed": len(checks),
        "incremental_and_full_refresh_sha256": incremental,
    }
    save_json(ROOT / "reports/recovery-validation.json", evidence)
    (ROOT / "web/recovery-data.js").write_text(
        "window.RECOVERY_DATA = " + json.dumps(evidence) + ";\n", encoding="utf-8"
    )
    print(json.dumps({"checks_passed": len(checks), "result": "pass"}))


if __name__ == "__main__":
    main()
