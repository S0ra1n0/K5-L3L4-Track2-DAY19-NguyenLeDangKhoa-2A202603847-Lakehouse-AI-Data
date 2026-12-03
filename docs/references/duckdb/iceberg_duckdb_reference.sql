-- =============================================================================
-- DuckDB Iceberg 1.5.3 (2026-05-29) & delta-rs Production Reference (Day 19)
-- =============================================================================
-- NOTE: Core LAB 19 tasks run 100% locally via Python + numpy + lakehouse_engine.py
-- without requiring DuckDB/PyIceberg binary installs. Use this SQL file to verify
-- syntax parity for DuckDB Iceberg 1.5.3 (REST Catalog, Time Travel, MERGE INTO,
-- Partition Transforms bucket/truncate, and Iceberg v3).

INSTALL iceberg;
LOAD iceberg;

-- -----------------------------------------------------------------------------
-- 1. Direct Path Read-Only vs. Catalog-Attached Read/Write
-- -----------------------------------------------------------------------------
-- Direct path scan is READ-ONLY (cannot INSERT/UPDATE/DELETE without Catalog):
SELECT chunk_id, doc_version, text
FROM iceberg_scan('/warehouse/logix/policy_chunks/metadata/v2.metadata.json');

-- Time Travel via iceberg_scan (NOTE: snapshot_from_id and snapshot_from_timestamp
-- are MUTUALLY EXCLUSIVE — pass only one):
SELECT chunk_id, doc_version, text
FROM iceberg_scan('/warehouse/logix/policy_chunks', snapshot_from_id => 1001);

-- Attach to an Iceberg REST Catalog (OpenAPI 3.1.1: loadTable=GET, updateTable=POST)
-- Required for atomic writes (INSERT / UPDATE / DELETE / MERGE INTO):
ATTACH 'logix_warehouse' AS logix_cat (
    TYPE ICEBERG,
    ENDPOINT 'http://localhost:8181'
);

-- -----------------------------------------------------------------------------
-- 2. Partitioned Table Creation (Hidden Partitioning: bucket + truncate)
--    NOTE: DuckDB Iceberg UPDATE/DELETE requires UNSORTED tables.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS logix_cat.logix.policy_chunks (
    chunk_id VARCHAR,
    doc_id VARCHAR,
    doc_version INTEGER,
    team VARCHAR,
    depot_id VARCHAR,
    region VARCHAR,
    chunk_hash VARCHAR,
    text VARCHAR
) PARTITIONED BY (bucket(16, depot_id), truncate(2, region));

-- -----------------------------------------------------------------------------
-- 3. Time Travel via Catalog (Read-Only — DOES NOT rollback the table!)
-- -----------------------------------------------------------------------------
SELECT * FROM logix_cat.logix.policy_chunks AT (VERSION => 1001);
SELECT * FROM logix_cat.logix.policy_chunks AT (TIMESTAMP => TIMESTAMP '2026-12-02 16:10:00');

-- -----------------------------------------------------------------------------
-- 4. Incremental Upsert with MERGE INTO (DuckDB iceberg 1.5.3+, policy updates within this Lakehouse example)
-- -----------------------------------------------------------------------------
MERGE INTO logix_cat.logix.policy_chunks AS target
USING staging_policy_updates AS src
ON target.chunk_id = src.chunk_id
WHEN MATCHED AND src.doc_version >= target.doc_version THEN
    UPDATE SET doc_version = src.doc_version, chunk_hash = src.chunk_hash, text = src.text
WHEN NOT MATCHED THEN
    INSERT (chunk_id, doc_id, doc_version, team, depot_id, region, chunk_hash, text)
    VALUES (src.chunk_id, src.doc_id, src.doc_version, src.team, src.depot_id, src.region, src.chunk_hash, src.text);

-- -----------------------------------------------------------------------------
-- 5. Partition Pruning Inspection (EXPLAIN)
-- -----------------------------------------------------------------------------
EXPLAIN
SELECT chunk_id, text
FROM logix_cat.logix.policy_chunks
WHERE depot_id = 'HN-CG' AND region LIKE 'HN%';

-- -----------------------------------------------------------------------------
-- 6. Logical DELETE (hides from latest snapshot only!)
--    Physical removal requires Iceberg maintenance:
--      CALL system.expire_snapshots('logix.policy_chunks', TIMESTAMP '...');
--      CALL system.remove_orphan_files('logix.policy_chunks');
-- -----------------------------------------------------------------------------
DELETE FROM logix_cat.logix.policy_chunks
WHERE chunk_id = 'CHUNK-RECALL-01';
