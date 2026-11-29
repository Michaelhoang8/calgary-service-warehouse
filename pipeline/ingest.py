"""Transactional revision ledger. Arrival order never determines source truth."""

from datetime import datetime
import gzip
import hashlib
import json
from pathlib import Path
import tempfile

import duckdb

from .source import FIELDS

SCHEMA = """
create schema if not exists bronze;
create table if not exists bronze.batches (
    batch_id varchar primary key, ingestion_sequence bigint unique,
    label varchar, observed_at timestamp, input_rows bigint,
    valid_rows bigint, quarantined_rows bigint, duplicate_rows bigint,
    new_versions bigint, changed_current bigint
);
create table if not exists bronze.versions (
    request_id varchar, requested_at timestamp, updated_at timestamp,
    closed_at timestamp, status varchar, channel varchar,
    service_name varchar, agency varchar, community_code varchar,
    community_name varchar, row_hash varchar, batch_id varchar,
    ingestion_sequence bigint, observed_at timestamp,
    primary key (request_id, updated_at)
);
create table if not exists bronze.quarantine (
    batch_id varchar, source_row bigint, request_id varchar,
    row_hash varchar, reason varchar, payload varchar
);
create table if not exists bronze.current_requests as select * from bronze.versions where false;
"""


def source_identity(files):
    """Hash decompressed response bytes, not mutable filenames or compression times."""
    digests = []
    for path in files:
        raw = (
            gzip.decompress(path.read_bytes())
            if path.suffix == ".gz"
            else path.read_bytes()
        )
        digests.append(hashlib.sha256(raw).hexdigest())
    return hashlib.sha256(json.dumps(digests).encode()).hexdigest()


def ingest(
    database,
    files,
    *,
    observed_at,
    label="public snapshot",
    fail_before_commit=False,
    full_snapshot=False,
):
    files = [Path(path).resolve() for path in files]
    datetime.fromisoformat(observed_at.replace("Z", "+00:00"))
    # Freeze exactly the bytes whose hashes define the batch. read_csv never
    # reopens mutable caller-owned paths after identity has been computed.
    staging = tempfile.TemporaryDirectory(prefix="calgary-ingest-")
    frozen, digests = [], []
    for index, path in enumerate(files):
        raw = (
            gzip.decompress(path.read_bytes())
            if path.suffix == ".gz"
            else path.read_bytes()
        )
        digests.append(hashlib.sha256(raw).hexdigest())
        target = Path(staging.name) / f"input-{index:03d}.csv"
        target.write_bytes(raw)
        frozen.append(target)
    batch_id = hashlib.sha256(json.dumps(digests).encode()).hexdigest()
    # Validate the supplied provenance clock before any database writes.
    connection = duckdb.connect(str(database))
    try:
        connection.execute(SCHEMA)
        prior = connection.execute(
            "select * from bronze.batches where batch_id=?", [batch_id]
        ).fetchone()
        if prior and not full_snapshot:
            return {
                "batch_id": batch_id,
                "replayed": True,
                "input_rows": prior[4],
                "changed_current": 0,
            }
        connection.execute("begin transaction")
        sequence = connection.execute(
            "select coalesce(max(ingestion_sequence),0)+1 from bronze.batches"
        ).fetchone()[0]
        connection.execute(
            "create temporary table incoming as select * from read_csv(?, all_varchar=true, header=true, null_padding=false)",
            [[str(path) for path in frozen]],
        )
        columns = [row[0] for row in connection.execute("describe incoming").fetchall()]
        if columns != FIELDS:
            raise ValueError(f"Source schema mismatch: {columns}")
        if full_snapshot:
            missing = connection.execute("""
                select count(*) from bronze.current_requests c
                where not exists(select 1 from incoming i where trim(i.service_request_id)=c.request_id)
            """).fetchone()[0]
            if missing:
                raise ValueError(
                    f"Full snapshot omitted {missing} previously accepted IDs; explicit deletion review required"
                )
        connection.execute(
            """
            create temporary table typed as
            select row_number() over () as source_row,
                to_json(i)::varchar as payload, sha256(to_json(i)) as row_hash,
                trim(service_request_id) as request_id,
                try_cast(requested_date as timestamp) as requested_at,
                try_cast(updated_date as timestamp) as updated_at,
                try_cast(closed_date as timestamp) as closed_at,
                trim(status_description) as status, coalesce(nullif(trim(source),''),'Unknown') as channel,
                trim(service_name) as service_name, coalesce(nullif(trim(agency_responsible),''),'Unknown') as agency,
                coalesce(nullif(trim(comm_code),''),'UNKNOWN') as community_code,
                coalesce(nullif(trim(comm_name),''),'Unknown') as community_name,
                case
                    when nullif(trim(service_request_id),'') is null then 'missing_request_id'
                    when try_cast(requested_date as timestamp) is null then 'invalid_requested_date'
                    when try_cast(updated_date as timestamp) is null then 'invalid_updated_date'
                    when nullif(trim(service_name),'') is null then 'missing_service'
                    when nullif(trim(status_description),'') is null then 'missing_status'
                    when nullif(closed_date,'') is not null and try_cast(closed_date as timestamp) is null then 'invalid_closed_date'
                    when try_cast(updated_date as timestamp) < try_cast(requested_date as timestamp) then 'update_before_request'
                    when try_cast(closed_date as timestamp) < try_cast(requested_date as timestamp) then 'closure_before_request'
                    when cast(try_cast(requested_date as timestamp) as date) > ?::date then 'request_after_snapshot'
                    when cast(try_cast(updated_date as timestamp) as date) > ?::date then 'update_after_snapshot'
                    when cast(try_cast(closed_date as timestamp) as date) > ?::date then 'closure_after_snapshot'
                    else null
                end as invalid_reason
            from incoming i
        """,
            [observed_at, observed_at, observed_at],
        )
        connection.execute("""
            create temporary table conflicts as
            select request_id, updated_at from typed where invalid_reason is null
            group by request_id, updated_at having count(distinct row_hash)>1
        """)
        connection.execute("""
            create temporary table classified as
            select t.*, coalesce(invalid_reason,
                case when c.request_id is not null then 'conflicting_version_in_batch'
                     when v.request_id is not null and v.row_hash <> t.row_hash then 'conflicting_version_in_ledger'
                end) as rejection
            from typed t
            left join conflicts c using(request_id, updated_at)
            left join bronze.versions v using(request_id, updated_at)
        """)
        if full_snapshot:
            rejected = connection.execute(
                "select count(*) from classified where rejection is not null"
            ).fetchone()[0]
            if rejected:
                raise ValueError(
                    f"Full snapshot has {rejected} rejected rows; publication blocked pending source review"
                )
            regressed = connection.execute("""
                select count(*) from bronze.current_requests c
                join (select request_id,max(updated_at) as updated_at from classified group by request_id) t using(request_id)
                where t.updated_at < c.updated_at
            """).fetchone()[0]
            if regressed:
                raise ValueError(
                    f"Full snapshot regressed {regressed} source versions; explicit source review required"
                )
            if prior:
                connection.execute("rollback")
                return {
                    "batch_id": batch_id,
                    "replayed": True,
                    "input_rows": prior[4],
                    "changed_current": 0,
                }
        connection.execute(
            """
            insert into bronze.quarantine
            select ?, source_row, request_id, row_hash, rejection, payload
            from classified where rejection is not null
        """,
            [batch_id],
        )
        connection.execute(
            """
            create temporary table new_versions as
            select t.request_id, t.requested_at, t.updated_at, t.closed_at, t.status,
                   t.channel, t.service_name, t.agency, t.community_code, t.community_name,
                   t.row_hash, ?::varchar as batch_id, ?::bigint as ingestion_sequence,
                   ?::timestamp as observed_at
            from classified t
            where rejection is null and not exists (
                select 1 from bronze.versions v
                where v.request_id=t.request_id and v.updated_at=t.updated_at
            )
            qualify row_number() over(partition by request_id,updated_at order by source_row)=1
        """,
            [batch_id, sequence, observed_at],
        )
        connection.execute("insert into bronze.versions select * from new_versions")
        connection.execute("""
            create temporary table replacements as
            select n.* from new_versions n left join bronze.current_requests c using(request_id)
            where c.request_id is null or n.updated_at > c.updated_at
            qualify row_number() over(partition by n.request_id order by n.updated_at desc)=1
        """)
        changed = connection.execute("select count(*) from replacements").fetchone()[0]
        connection.execute(
            "delete from bronze.current_requests where request_id in (select request_id from replacements)"
        )
        connection.execute(
            "insert into bronze.current_requests select * from replacements"
        )
        total = connection.execute("select count(*) from typed").fetchone()[0]
        rejected = connection.execute(
            "select count(*) from classified where rejection is not null"
        ).fetchone()[0]
        distinct_valid = connection.execute(
            "select count(*) from (select distinct request_id, updated_at, row_hash from classified where rejection is null)"
        ).fetchone()[0]
        new = connection.execute("select count(*) from new_versions").fetchone()[0]
        duplicates = total - rejected - distinct_valid
        connection.execute(
            "insert into bronze.batches values (?,?,?,?,?,?,?,?,?,?)",
            [
                batch_id,
                sequence,
                label,
                observed_at,
                total,
                total - rejected,
                rejected,
                duplicates,
                new,
                changed,
            ],
        )
        if fail_before_commit:
            raise RuntimeError("Deliberate test failure before commit")
        connection.execute("commit")
        return {
            "batch_id": batch_id,
            "replayed": False,
            "ingestion_sequence": sequence,
            "input_rows": total,
            "quarantined_rows": rejected,
            "duplicate_rows": duplicates,
            "new_versions": new,
            "changed_current": changed,
        }
    except Exception:
        try:
            connection.execute("rollback")
        except duckdb.Error:
            pass
        raise
    finally:
        connection.close()
        staging.cleanup()
