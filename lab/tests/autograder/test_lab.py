import json
import math
from pathlib import Path
import pytest

RAW_DATA_DIR = Path(__file__).resolve().parents[2] / "raw-data"


def test_m1_run_manifest_pins_snapshot_model_prompt_and_index(lab):
    m = lab.build_run_manifest(
        run_id="run-001",
        table_name="logix.policy_chunks",
        snapshot_id=1001,
        model_id="Qwen3-Embedding-0.6B-LocalZeroKey",
        dimension=64,
        prompt_version="ops-v2.3",
        index_version="cosine-v1",
    )
    assert m["snapshot_id"] == 1001
    assert m["model_id"] == "Qwen3-Embedding-0.6B-LocalZeroKey"
    assert m["prompt_version"] == "ops-v2.3"
    assert m["index_version"] == "cosine-v1"

def test_m1_time_travel_reconstructs_v1_from_manifest_without_rollback(tmp_path, lab):
    res = lab.run_time_travel_proof(tmp_path / "m1")
    manifest_file = Path(res["manifest_path"])
    assert manifest_file.exists()
    assert manifest_file.is_file(), "M1 must return the path of the generated run_manifest.json"
    manifest_data = json.loads(manifest_file.read_text(encoding="utf-8"))
    assert manifest_data["snapshot_id"] == res["snap_v1"]

    assert "1.5%" in res["historical_cod_text"]
    assert "2.0%" in res["latest_cod_text"]
    assert res["snap_v2"] > res["snap_v1"]
    assert res["current_snapshot_after_time_travel"] == res["snap_v2"]
    assert res["read_did_not_rollback"] is True
    assert len(res["historical_chunk_hashes"]) == 8

def test_m2_direct_path_blocks_writes_and_catalog_commits_atomically(tmp_path, lab):
    res = lab.run_direct_vs_catalog_drill(tmp_path / "m2")
    assert res["direct_read_count"] == 8
    assert res["direct_write_blocked"] is True
    assert res["catalog_count_after_write"] == 9
    assert res["catalog_snapshot_advanced"] is True

def test_m3_logical_delete_hides_from_latest_but_keeps_prior_snapshot_and_file(tmp_path, lab):
    res = lab.run_delete_but_still_there_drill(tmp_path / "m3")
    assert res["present_in_latest"] is False
    assert res["present_in_prior_snapshot"] is True
    assert res["physical_file_exists_after_delete"] is True

def test_m3_expire_snapshots_and_orphan_cleanup_physically_purge_recalled_file(tmp_path, lab):
    res = lab.run_delete_but_still_there_drill(tmp_path / "m3_purge")
    assert res["prior_snapshot_readable_after_expire"] is False
    assert res["physical_file_exists_after_expire_before_orphan"] is True
    assert res["physical_file_exists_after_orphan_cleanup"] is False
    assert len(res["removed_orphan_files"]) >= 1

def test_m4_incremental_reembed_only_embeds_changed_content_hashes(lab):
    res = lab.run_hash_keyed_reembed_drill()
    assert res["initial_embed_calls"] == 8
    assert res["incremental_embed_calls"] == 2

def test_m4_vector_coexistence_preserves_old_and_new_mrl_dimensions(lab):
    res = lab.run_hash_keyed_reembed_drill()
    assert res["cutover_dim128_calls"] == 8
    assert res["total_embedding_rows"] == 18  # 8 (v1, 64d) + 2 (v2 diff, 64d) + 8 (v2, 128d)
    assert res["has_both_dim64_and_dim128"] is True

def test_m5_partition_pruning_skips_non_matching_depot_and_region_files(tmp_path, lab):
    res = lab.run_partition_pruning_drill(tmp_path / "m5")
    assert res["total_files"] == 4
    assert res["files_pruned"] >= 2
    assert res["files_scanned"] < res["total_files"]
    assert res["matched_chunk_ids"] == ["CHUNK-COD-01A", "CHUNK-COD-01B"]

@pytest.mark.stretch
def test_s1_iceberg_v2_to_v3_upgrade_creates_puffin_dv_and_preserves_time_travel(tmp_path, lab):
    res = lab.run_v2_to_v3_upgrade_drill(tmp_path / "s1")
    assert res["format_version_after_upgrade"] == 3
    assert res["v2_snapshot_count"] == 8
    assert res["v3_snapshot_count"] == 7
    assert res["puffin_dv_created"] is True
    assert res["row_ids_present"] is True

@pytest.mark.stretch
def test_s1_v2_and_v3_time_travel_diff_matches_deleted_chunk(tmp_path, lab):
    res = lab.run_v2_to_v3_upgrade_drill(tmp_path / "s1_diff")
    assert res["v2_snapshot_count"] - res["v3_snapshot_count"] == 1
