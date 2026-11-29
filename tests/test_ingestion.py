import csv
import gzip
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import duckdb

from pipeline.ingest import ingest, source_identity
from pipeline.source import FIELDS, refresh


def request(identifier="A", updated="2025-01-02T00:00:00", closed="", status="Open"):
    return dict(
        zip(
            FIELDS,
            [
                identifier,
                "2025-01-01T00:00:00",
                updated,
                closed,
                status,
                "Web",
                "Road maintenance",
                "Roads",
                "ABC",
                "Example community",
            ],
        )
    )


def write_rows(path, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return path


class IngestionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.db = self.root / "test.duckdb"

    def tearDown(self):
        self.temporary.cleanup()

    def load(self, rows, name="input.csv", **kwargs):
        path = write_rows(self.root / name, rows)
        return ingest(
            self.db, [path], observed_at="2026-01-10T00:00:00+00:00", **kwargs
        )

    def scalar(self, sql):
        with duckdb.connect(str(self.db)) as connection:
            return connection.execute(sql).fetchone()[0]

    def test_replay_is_noop(self):
        first = self.load([request()])
        replay = self.load([request()])
        self.assertEqual(first["batch_id"], replay["batch_id"])
        self.assertTrue(replay["replayed"])
        self.assertEqual(self.scalar("select count(*) from bronze.batches"), 1)
        self.assertEqual(self.scalar("select count(*) from bronze.versions"), 1)

    def test_duplicate_rows_do_not_multiply_requests(self):
        result = self.load([request(), request()])
        self.assertEqual(result["duplicate_rows"], 1)
        self.assertEqual(result["new_versions"], 1)

    def test_old_arrival_retains_history_without_regressing_current(self):
        self.load(
            [
                request(
                    updated="2025-02-01T00:00:00",
                    closed="2025-02-01T00:00:00",
                    status="Closed",
                )
            ]
        )
        result = self.load([request()], name="late.csv")
        self.assertEqual(result["changed_current"], 0)
        self.assertEqual(self.scalar("select count(*) from bronze.versions"), 2)
        self.assertEqual(
            self.scalar("select status from bronze.current_requests"), "Closed"
        )

    def test_new_revision_changes_current_once(self):
        self.load([request()])
        result = self.load(
            [
                request(
                    updated="2025-01-03T00:00:00",
                    closed="2025-01-03T00:00:00",
                    status="Closed",
                )
            ],
            name="revision.csv",
        )
        self.assertEqual(result["changed_current"], 1)
        self.assertEqual(self.scalar("select count(*) from bronze.current_requests"), 1)
        self.assertEqual(self.scalar("select count(*) from bronze.versions"), 2)

    def test_tied_version_conflict_quarantines_incoming(self):
        self.load([request()])
        conflict = request(status="Closed", closed="2025-01-02T00:00:00")
        result = self.load([conflict], name="conflict.csv")
        self.assertEqual(result["quarantined_rows"], 1)
        self.assertEqual(
            self.scalar("select status from bronze.current_requests"), "Open"
        )

    def test_conflicting_rows_in_one_batch_are_both_quarantined(self):
        conflict = request(status="Closed", closed="2025-01-02T00:00:00")
        result = self.load([request(), conflict])
        self.assertEqual(result["quarantined_rows"], 2)
        self.assertEqual(result["new_versions"], 0)

    def test_malformed_date_is_quarantined_not_repaired(self):
        bad = request()
        bad["requested_date"] = "2025-02-30"
        result = self.load([request(), bad])
        self.assertEqual(result["quarantined_rows"], 1)
        self.assertEqual(result["new_versions"], 1)

    def test_negative_duration_is_quarantined(self):
        result = self.load([request(closed="2024-12-31T00:00:00", status="Closed")])
        self.assertEqual(result["quarantined_rows"], 1)

    def test_future_closure_is_quarantined(self):
        result = self.load([request(closed="2027-01-01T00:00:00", status="Closed")])
        self.assertEqual(result["quarantined_rows"], 1)

    def test_same_calendar_day_does_not_invent_source_timezone(self):
        result = self.load([request(closed="2026-01-10T23:59:00", status="Closed")])
        self.assertEqual(result["quarantined_rows"], 0)

    def test_full_snapshot_deletion_fails_closed(self):
        self.load([request("A"), request("B")], full_snapshot=True)
        with self.assertRaisesRegex(ValueError, "omitted"):
            self.load([request("A")], name="missing.csv", full_snapshot=True)
        self.assertEqual(self.scalar("select count(*) from bronze.current_requests"), 2)
        self.assertEqual(self.scalar("select count(*) from bronze.batches"), 1)

    def test_invalid_full_snapshot_cannot_publish_stale_prior_version(self):
        self.load([request()], full_snapshot=True)
        with self.assertRaisesRegex(ValueError, "rejected rows"):
            self.load(
                [request(closed="bad date")], name="invalid.csv", full_snapshot=True
            )
        self.assertEqual(self.scalar("select count(*) from bronze.batches"), 1)

    def test_replaying_older_full_snapshot_cannot_hide_removed_id(self):
        self.load([request("A")], full_snapshot=True)
        self.load([request("A"), request("B")], name="expanded.csv", full_snapshot=True)
        with self.assertRaisesRegex(ValueError, "omitted"):
            self.load([request("A")], name="old.csv", full_snapshot=True)

    def test_older_full_snapshot_cannot_regress_current_version(self):
        self.load([request()], full_snapshot=True)
        self.load(
            [request(updated="2025-02-01T00:00:00")], name="new.csv", full_snapshot=True
        )
        with self.assertRaisesRegex(ValueError, "regressed"):
            self.load([request()], name="old.csv", full_snapshot=True)

    def test_closed_with_no_date_is_retained_for_explicit_unknown_metric(self):
        result = self.load([request(status="Closed")])
        self.assertEqual(result["quarantined_rows"], 0)
        self.assertIsNone(self.scalar("select closed_at from bronze.current_requests"))

    def test_atomic_rollback_then_retry(self):
        with self.assertRaisesRegex(RuntimeError, "Deliberate"):
            self.load([request()], fail_before_commit=True)
        self.assertEqual(self.scalar("select count(*) from bronze.versions"), 0)
        self.assertEqual(self.scalar("select count(*) from bronze.batches"), 0)
        self.assertEqual(self.load([request()])["changed_current"], 1)

    def test_schema_drift_does_not_partially_commit(self):
        path = self.root / "drift.csv"
        path.write_text("unexpected\nvalue\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "schema mismatch"):
            ingest(self.db, [path], observed_at="2026-01-01T00:00:00")
        self.assertEqual(self.scalar("select count(*) from bronze.batches"), 0)

    def test_reader_uses_frozen_hashed_input(self):
        path = write_rows(self.root / "mutable.csv", [request()])
        expected = source_identity([path])
        original_connect = duckdb.connect

        def change_input_then_connect(*args, **kwargs):
            write_rows(path, [request(identifier="DIFFERENT")])
            return original_connect(*args, **kwargs)

        with patch(
            "pipeline.ingest.duckdb.connect", side_effect=change_input_then_connect
        ):
            result = ingest(self.db, [path], observed_at="2026-01-01T00:00:00")
        self.assertEqual(result["batch_id"], expected)
        self.assertEqual(
            self.scalar("select request_id from bronze.current_requests"), "A"
        )


class RefreshTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        (self.root / "data/raw").mkdir(parents=True)
        self.manifest = self.root / "data/source-manifest.json"
        self.manifest.write_bytes(b'{"accepted":"previous snapshot"}')
        self.previous = self.root / "data/raw/previous.csv.gz"
        self.previous.write_bytes(gzip.compress(b"previous bytes"))
        self.original = (self.manifest.read_bytes(), self.previous.read_bytes())
        self.page = write_rows(
            self.root / "page.csv", [request("A"), request("B")]
        ).read_bytes()

    def tearDown(self):
        self.temporary.cleanup()

    def test_interrupted_refresh_preserves_accepted_snapshot(self):
        csv_calls = 0

        def fetcher(url):
            nonlocal csv_calls
            if "/api/views/" in url:
                return b'{"rowsUpdatedAt":123}'
            if ".json?" in url:
                return b'[{"n":"3"}]'
            csv_calls += 1
            if csv_calls == 1:
                return self.page
            raise OSError("Deliberate interrupted download")

        with patch("pipeline.source.time.sleep"):
            with self.assertRaisesRegex(OSError, "interrupted"):
                refresh(self.root, fetcher, page_size=2)
        self.assertEqual(
            (self.manifest.read_bytes(), self.previous.read_bytes()), self.original
        )
        self.assertEqual(len(list((self.root / "data/raw").iterdir())), 1)

    def test_publisher_revision_during_refresh_rejects_manifest(self):
        metadata_calls = 0

        def fetcher(url):
            nonlocal metadata_calls
            if "/api/views/" in url:
                metadata_calls += 1
                return json.dumps({"rowsUpdatedAt": metadata_calls}).encode()
            if ".json?" in url:
                return b'[{"n":"2"}]'
            return self.page

        with self.assertRaisesRegex(ValueError, "changed the dataset"):
            refresh(self.root, fetcher, page_size=3)
        self.assertEqual(
            (self.manifest.read_bytes(), self.previous.read_bytes()), self.original
        )

    def test_valid_refresh_commits_content_addressed_pages(self):
        def fetcher(url):
            if "/api/views/" in url:
                return b'{"rowsUpdatedAt":123}'
            if ".json?" in url:
                return b'[{"n":"2"}]'
            return self.page

        manifest = refresh(self.root, fetcher, page_size=3)
        self.assertEqual(manifest["downloaded_rows"], 2)
        page = manifest["pages"][0]
        self.assertIn(page["response_sha256"], page["file"])
        self.assertEqual(
            gzip.decompress((self.root / page["file"]).read_bytes()), self.page
        )
        self.assertEqual(self.previous.read_bytes(), self.original[1])


if __name__ == "__main__":
    unittest.main()
