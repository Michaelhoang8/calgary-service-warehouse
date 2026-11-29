"""Offline warehouse build, contract checks and portable review exports."""

import argparse
import csv
from datetime import date, datetime
from decimal import Decimal
import gzip
import hashlib
import http.server
import json
import os
from pathlib import Path
import subprocess
import sys

import duckdb

from .ingest import ingest
from .source import ROOT, refresh


def encode(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    raise TypeError(type(value).__name__)


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, default=encode, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def query(connection, sql):
    result = connection.execute(sql)
    names = [column[0] for column in result.description]
    return [dict(zip(names, row)) for row in result.fetchall()]


def run_dbt(database, full_refresh=False, report_as_of=None):
    if report_as_of is None:
        report_as_of = verify_source()["retrieval_finished_utc"]
    executable = Path(sys.executable).parent / ("dbt.exe" if os.name == "nt" else "dbt")
    environment = os.environ.copy()
    environment["WAREHOUSE_PATH"] = str(Path(database).resolve())
    environment["DBT_SEND_ANONYMOUS_USAGE_STATS"] = "false"
    command = [
        str(executable),
        "build",
        "--project-dir",
        str(ROOT / "warehouse"),
        "--profiles-dir",
        str(ROOT / "warehouse"),
        "--no-use-colors",
        "--vars",
        json.dumps({"report_as_of": report_as_of}),
    ]
    if full_refresh:
        command.append("--full-refresh")
    completed = subprocess.run(
        command,
        env=environment,
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
    )
    (ROOT / "runtime").mkdir(exist_ok=True)
    (ROOT / "runtime/dbt-last-run.log").write_text(
        completed.stdout + completed.stderr, encoding="utf-8"
    )
    if completed.returncode:
        raise RuntimeError(completed.stdout[-12000:] + completed.stderr[-3000:])
    results = json.loads(
        (ROOT / "warehouse/target/run_results.json").read_text(encoding="utf-8")
    )
    return [
        {"node": item["unique_id"], "status": item["status"]}
        for item in results["results"]
    ]


def verify_source():
    manifest = json.loads(
        (ROOT / "data/source-manifest.json").read_text(encoding="utf-8")
    )
    for page in manifest["pages"]:
        compressed = (ROOT / page["file"]).read_bytes()
        if hashlib.sha256(compressed).hexdigest() != page["compressed_sha256"]:
            raise ValueError(f'Compressed source hash mismatch: {page["file"]}')
        if (
            hashlib.sha256(gzip.decompress(compressed)).hexdigest()
            != page["response_sha256"]
        ):
            raise ValueError(f'Raw response hash mismatch: {page["file"]}')
    if sum(page["rows"] for page in manifest["pages"]) != manifest["downloaded_rows"]:
        raise ValueError("Manifest row counts do not reconcile")
    return manifest


def export_report(database, dbt_results, ingestion):
    manifest = verify_source()
    dbt_manifest = json.loads(
        (ROOT / "warehouse/target/manifest.json").read_text(encoding="utf-8")
    )
    lineage = sorted(
        [
            {
                "id": node["unique_id"],
                "name": node["name"],
                "kind": node["resource_type"],
                "path": node.get("original_file_path", "").replace("\\", "/"),
                "parents": node.get("depends_on", {}).get("nodes", []),
                "description": node.get("description", ""),
            }
            for node in list(dbt_manifest["nodes"].values())
            + list(dbt_manifest["sources"].values())
            if node["resource_type"] in ("model", "source")
        ],
        key=lambda node: node["id"],
    )
    with duckdb.connect(str(database), read_only=True) as connection:
        summary = query(
            connection,
            """
            select count(*) as accepted_requests,
                count(*) filter(where status='Open') as open_requests,
                count(*) filter(where status='Closed') as closed_requests,
                count(*) filter(where outcome_quality<>'usable') as outcome_unknown,
                min(requested_at) as first_request,max(requested_at) as last_request,
                max(updated_at) as latest_source_update,
                count(distinct service_key) as services,
                count(distinct community_code) as communities
            from analytics.fct_requests
        """,
        )[0]
        monthly = query(
            connection,
            "select * from analytics.mart_service_month order by request_month,service_name,agency",
        )
        services = query(
            connection,
            """
            select s.service_key,s.service_name,s.agency,count(*) as requests,
                count(*) filter(where status='Open') as open_requests,
                count(*) filter(where outcome_quality<>'usable') as outcome_unknown,
                round(quantile_cont(closure_days,0.5),2) as median_closed_days,
                round(quantile_cont(closure_days,0.9),2) as p90_closed_days
            from analytics.fct_requests f join analytics.dim_service s using(service_key)
            group by s.service_key,s.service_name,s.agency
            order by requests desc,service_name,agency,service_key
        """,
        )
        communities = query(
            connection,
            "select * from analytics.mart_community order by requests desc,community_code",
        )
        quarantine = query(
            connection,
            "select reason,count(*) as rows from bronze.quarantine group by reason order by rows desc,reason",
        )
        quality = query(
            connection,
            "select outcome_quality,count(*) as rows from analytics.fct_requests group by outcome_quality order by rows desc,outcome_quality",
        )
        samples = query(
            connection,
            """
            select request_id, requested_at, updated_at, closed_at, status,
                outcome_quality, service_name, community_name
            from analytics.stg_requests where outcome_quality<>'usable'
            order by request_id limit 25
        """,
        )
        batches = query(
            connection, "select * from bronze.batches order by ingestion_sequence"
        )
        statuses = query(
            connection,
            "select status,count(*) as rows from analytics.fct_requests group by status order by rows desc",
        )
    data = {
        "source": {
            "provider": manifest["provider"],
            "url": manifest["catalogue_url"],
            "retrieved_at": manifest["retrieval_finished_utc"],
            "cohort": "Requests submitted in 2025",
            "raw_rows": manifest["downloaded_rows"],
            "pages": len(manifest["pages"]),
        },
        "summary": summary,
        "monthly": monthly,
        "services": services,
        "communities": communities,
        "quarantine": quarantine,
        "quality": quality,
        "examples": samples,
        "statuses": statuses,
        "batches": batches,
        "lineage": lineage,
        "dbt": {
            "models": sum(item["node"].startswith("model.") for item in dbt_results),
            "tests": sum(item["node"].startswith("test.") for item in dbt_results),
            "all_passed": all(
                item["status"] in ("success", "pass") for item in dbt_results
            ),
        },
    }
    save_json(ROOT / "reports/review-data.json", data)
    save_json(ROOT / "reports/dbt-validation.json", dbt_results)
    save_json(ROOT / "reports/ingestion.json", batches)
    (ROOT / "web").mkdir(exist_ok=True)
    (ROOT / "web/review-data.js").write_text(
        "window.REVIEW_DATA = "
        + json.dumps(data, default=encode, ensure_ascii=False)
        + ";\n",
        encoding="utf-8",
    )
    with (ROOT / "reports/service-month.csv").open(
        "w", newline="", encoding="utf-8"
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=list(monthly[0]))
        writer.writeheader()
        writer.writerows(monthly)
    return data


def build(database, full_refresh=False):
    database = Path(database).resolve()
    database.parent.mkdir(parents=True, exist_ok=True)
    manifest = verify_source()
    result = ingest(
        database,
        [ROOT / page["file"] for page in manifest["pages"]],
        observed_at=manifest["retrieval_finished_utc"],
        label="Calgary public 2025 cohort",
        full_snapshot=True,
    )
    dbt_results = run_dbt(
        database, full_refresh, report_as_of=manifest["retrieval_finished_utc"]
    )
    data = export_report(database, dbt_results, result)
    print(
        json.dumps(
            {
                "accepted": data["summary"]["accepted_requests"],
                "dbt": data["dbt"],
                "ingestion": result,
            },
            indent=2,
        )
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["build", "refresh", "serve"])
    parser.add_argument("--database", default=str(ROOT / "runtime/warehouse.duckdb"))
    parser.add_argument("--full-refresh", action="store_true")
    parser.add_argument("--port", type=int, default=8781)
    args = parser.parse_args()
    if args.command == "refresh":
        refresh()
    elif args.command == "build":
        build(args.database, args.full_refresh)
    else:
        from functools import partial

        server = http.server.ThreadingHTTPServer(
            ("127.0.0.1", args.port),
            partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT)),
        )
        print(f"http://127.0.0.1:{args.port}/web/", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
