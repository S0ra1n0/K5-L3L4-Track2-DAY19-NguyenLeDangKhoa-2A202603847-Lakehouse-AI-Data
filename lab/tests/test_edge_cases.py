import json
import math
from pathlib import Path
import pytest

RAW_DATA_DIR = Path(__file__).resolve().parent.parent / "raw-data"


def test_explicit_rollback_creates_separate_catalog_commit(tmp_path, engine):
    catalog = engine.LocalIcebergCatalog(tmp_path)
    table = catalog.create_table("logix.rollback_test", format_version=2)
    s1, _ = table.append_rows([{"chunk_id": "C1", "text": "v1"}])
    s2, _ = table.append_rows([{"chunk_id": "C2", "text": "v2"}])
    assert table.current_snapshot_id == s2

    # Rollback explicitly changes current_snapshot_id via new catalog metadata version
    ver_before = catalog.get_table_pointer("logix.rollback_test")["version"]
    table.rollback_to_snapshot(s1)
    ver_after = catalog.get_table_pointer("logix.rollback_test")["version"]
    assert ver_after == ver_before + 1
    assert table.current_snapshot_id == s1
    assert len(table.read_rows()) == 1

def test_catalog_cas_rejects_stale_concurrent_writer(tmp_path, engine):
    catalog = engine.LocalIcebergCatalog(tmp_path)
    table = catalog.create_table("logix.cas_test", format_version=2)
    table.append_rows([{"chunk_id": "C1", "text": "ok"}])

    with pytest.raises(RuntimeError, match="Optimistic concurrency conflict"):
        catalog.compare_and_swap("logix.cas_test", expected_version=1, new_version=2, new_metadata_path=table.metadata_path)

def test_mrl_embedder_unit_norm_and_valid_dim_bounds(engine):
    emb = engine.DeterministicMrlEmbedder()
    v64 = emb.embed("Chinh sach COD LogiX-VN", dimension=64)
    v128 = emb.embed("Chinh sach COD LogiX-VN", dimension=128)
    assert len(v64) == 64
    assert len(v128) == 128
    assert math.isclose(math.sqrt(sum(x * x for x in v64)), 1.0, rel_tol=1e-4)
    with pytest.raises(ValueError):
        emb.embed("invalid", dimension=16)


def test_rejected_metadata_commit_preserves_winner(tmp_path, engine):
    catalog = engine.LocalIcebergCatalog(tmp_path)
    table = catalog.create_table("review.cas")
    version, _, old_meta = table._load_metadata()
    snapshot, _ = table.append_rows([{"chunk_id": "winner", "text": "keep"}])
    winner_path = table.metadata_path
    winner_bytes = winner_path.read_bytes()
    with pytest.raises(RuntimeError, match="Optimistic concurrency conflict"):
        table._commit_metadata(version, old_meta)
    assert winner_path.read_bytes() == winner_bytes
    assert table.current_snapshot_id == snapshot
    assert [r["chunk_id"] for r in table.read_rows()] == ["winner"]

def test_competing_appends_cannot_overwrite_manifest_list(tmp_path, engine):
    import copy
    import threading
    from concurrent.futures import ThreadPoolExecutor
    catalog = engine.LocalIcebergCatalog(tmp_path)
    catalog.create_table("review.race")
    barrier = threading.Barrier(2)
    def append(key):
        writer_catalog = engine.LocalIcebergCatalog(tmp_path)
        table = writer_catalog.load_table("review.race")
        original = table._load_metadata
        def stale_read():
            value = copy.deepcopy(original())
            barrier.wait(timeout=10)
            return value
        table._load_metadata = stale_read
        try:
            table.append_rows([{"chunk_id": key, "text": key}])
            return key
        except RuntimeError as error:
            assert "Optimistic concurrency conflict" in str(error)
            return None
    with ThreadPoolExecutor(max_workers=2) as pool:
        winners = list(pool.map(append, ["A", "B"]))
    winners = [key for key in winners if key is not None]
    assert len(winners) == 1
    assert [r["chunk_id"] for r in catalog.load_table("review.race").read_rows()] == winners

def test_position_delete_does_not_hide_later_row_with_same_key(tmp_path, engine):
    catalog = engine.LocalIcebergCatalog(tmp_path)
    table = catalog.create_table("review.delete")
    old_snapshot, _ = table.append_rows([{"chunk_id": "A", "text": "old"}, {"chunk_id": "B", "text": "keep"}])
    table.logical_delete(["A"])
    table.append_rows([{"chunk_id": "A", "text": "new"}])
    rows = table.read_rows()
    assert {(r["chunk_id"], r["text"]) for r in rows} == {("A", "new"), ("B", "keep")}
    assert next(r["text"] for r in table.read_rows(snapshot_id=old_snapshot) if r["chunk_id"] == "A") == "old"

def test_create_existing_table_preserves_data(tmp_path, engine):
    catalog = engine.LocalIcebergCatalog(tmp_path)
    table = catalog.create_table("review.existing")
    table.append_rows([{"chunk_id": "A"}])
    with pytest.raises(ValueError, match="already exists"):
        catalog.create_table("review.existing")
    assert [r["chunk_id"] for r in table.read_rows()] == ["A"]
