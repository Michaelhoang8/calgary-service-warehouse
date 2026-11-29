"""Deliberate, bounded refresh of the public 2025 request cohort."""

import csv
from datetime import datetime, timezone
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
FIELDS = [
    "service_request_id",
    "requested_date",
    "updated_date",
    "closed_date",
    "status_description",
    "source",
    "service_name",
    "agency_responsible",
    "comm_code",
    "comm_name",
]
API = "https://data.calgary.ca/resource/iahh-g8bj"
COHORT = (
    "requested_date >= '2025-01-01T00:00:00' AND requested_date < '2026-01-01T00:00:00'"
)
METADATA = "https://data.calgary.ca/api/views/iahh-g8bj.json"


def fetch(url):
    request = Request(
        url, headers={"User-Agent": "CalgaryServiceWarehouse/1.0 public-data portfolio"}
    )
    with urlopen(request, timeout=120) as response:
        return response.read()


def refresh(root=ROOT, fetcher=fetch, page_size=100000):
    if not 1 <= page_size <= 100000:
        raise ValueError("Page size must be between 1 and 100000")
    destination = root / "data/raw"
    destination.mkdir(parents=True, exist_ok=True)
    start = datetime.now(timezone.utc).isoformat()
    metadata = json.loads(fetcher(METADATA))
    count_url = (
        API + ".json?" + urlencode({"$select": "count(*) as n", "$where": COHORT})
    )
    expected = int(json.loads(fetcher(count_url))[0]["n"])
    pages, identifiers, last_key = [], set(), ""
    staged = []
    while True:
        where = COHORT + (f" AND service_request_id > '{last_key}'" if last_key else "")
        url = (
            API
            + ".csv?"
            + urlencode(
                {
                    "$select": ",".join(FIELDS),
                    "$where": where,
                    "$order": "service_request_id ASC",
                    "$limit": page_size,
                }
            )
        )
        raw = fetcher(url)
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        if reader.fieldnames != FIELDS:
            raise ValueError(f"Unexpected source columns: {reader.fieldnames}")
        rows = list(reader)
        if not rows:
            break
        keys = [row["service_request_id"] for row in rows]
        if (
            keys != sorted(keys)
            or len(set(keys)) != len(keys)
            or identifiers.intersection(keys)
        ):
            raise ValueError(
                "Source identifier order or uniqueness changed during paging"
            )
        if last_key and keys[0] <= last_key:
            raise ValueError("Keyset did not advance")
        identifiers.update(keys)
        last_key = keys[-1]
        digest = hashlib.sha256(raw).hexdigest()
        name = f"calgary-311-2025-{digest}.csv.gz"
        compressed = gzip.compress(raw, mtime=0)
        staged.append((name, compressed))
        pages.append(
            {
                "file": "data/raw/" + name,
                "request_url": url,
                "rows": len(rows),
                "first_id": keys[0],
                "last_id": last_key,
                "response_sha256": digest,
                "compressed_sha256": hashlib.sha256(compressed).hexdigest(),
            }
        )
        print(
            json.dumps(
                {"page": len(pages), "rows": len(rows), "total": len(identifiers)}
            ),
            flush=True,
        )
        if len(rows) < page_size:
            break
        time.sleep(1.1)
    after = json.loads(fetcher(METADATA))
    final_count = int(json.loads(fetcher(count_url))[0]["n"])
    if expected != len(identifiers) or expected != final_count:
        raise ValueError(
            "Cohort count changed or paging was incomplete; manifest not accepted"
        )
    if metadata.get("rowsUpdatedAt") != after.get("rowsUpdatedAt"):
        raise ValueError(
            "Publisher changed the dataset during extraction; manifest not accepted"
        )
    manifest = {
        "provider": "The City of Calgary",
        "dataset": "311 Service Requests",
        "catalogue_url": "https://data.calgary.ca/Services-and-Amenities/311-Service-Requests/iahh-g8bj",
        "licence_url": "https://data.calgary.ca/d/Open-Data-Terms/u45n-7awa",
        "metadata_url": METADATA,
        "cohort_predicate": COHORT,
        "retrieval_started_utc": start,
        "retrieval_finished_utc": datetime.now(timezone.utc).isoformat(),
        "publisher_rows_updated_at_before": metadata.get("rowsUpdatedAt"),
        "publisher_rows_updated_at_after": after.get("rowsUpdatedAt"),
        "source_count_before": expected,
        "source_count_after": final_count,
        "downloaded_rows": len(identifiers),
        "unique_request_ids": len(identifiers),
        "fields": FIELDS,
        "pages": pages,
        "selection_note": "Full 2025 request cohort. Address and coordinates were never requested. Floating timestamps retain publisher calendar dates; no timezone is inferred.",
        "consistency_note": "Stable unique-ID keyset paging, equal before/after cohort counts and unchanged publisher dataset update marker. Public API does not offer a database snapshot transaction.",
    }
    # Until validation succeeds, the accepted manifest and its files are untouched.
    # Content-addressed pages are immutable; the single manifest is the commit point.
    for name, compressed in staged:
        target = destination / name
        if target.exists() and target.read_bytes() != compressed:
            raise ValueError(
                "Existing content-addressed page differs; refusing overwrite"
            )
        if not target.exists():
            with tempfile.NamedTemporaryFile(dir=destination, delete=False) as pending:
                pending.write(compressed)
                temporary_path = Path(pending.name)
            os.replace(temporary_path, target)
    with tempfile.NamedTemporaryFile(dir=root / "data", delete=False) as pending:
        pending.write((json.dumps(manifest, indent=2) + "\n").encode("utf-8"))
        temporary_path = Path(pending.name)
    os.replace(temporary_path, root / "data/source-manifest.json")
    return manifest


if __name__ == "__main__":
    refresh()
