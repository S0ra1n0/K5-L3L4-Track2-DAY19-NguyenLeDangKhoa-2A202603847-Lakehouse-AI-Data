"""Zero-Key Local Iceberg-Architecture Lakehouse Engine for LAB 19 (Day 19).

Educational simulation of Iceberg concepts, using a custom JSON/JSONL layout:
    <warehouse>/<namespace>/<table>/
        metadata/vN-<uuid>.metadata.json           (schema, format-version 2/3, snapshots, current-snapshot-id)
        metadata/snap-<id>-<uuid>-manifest-list.json
        metadata/manifest-<uuid>.json       (immutable; data files + partition stats + min/max)
        data/part-<uuid>.jsonl              (immutable NDJSON data files)
        puffin/dv-<uuid>.json               (simulated v3 deletion-vector sidecars; NOT binary Puffin)
    <warehouse>/catalog.json                (REST-style atomic CAS commit pointer)

Also provides:
- `DeterministicMrlEmbedder`: zero-key numpy MRL embedder (32-1024 dims, L2-normalized) with exact call counter
- `DirectPathTableReader`: read-only direct file-path reader that rejects writes without a catalog
- `bucket_transform` & `truncate_transform` for manifest-level partition pruning

Runs on Python 3.9+ stdlib + numpy — zero paid API keys, zero cloud or binary installs required.
"""

from __future__ import annotations

import hashlib
import contextlib
import os
import json
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np


@contextlib.contextmanager
def _catalog_lock(path: Path):
    """Serialize catalog writers across processes on Windows and POSIX."""
    with path.open("a+b") as handle:
        if handle.seek(0, os.SEEK_END) == 0:
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == "nt":
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def compute_chunk_hash(text: str) -> str:
    """Canonical SHA-256 content hash for deduplication & incremental re-embedding."""
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()


def bucket_transform(value: str, num_buckets: int = 4) -> int:
    """Deterministic Iceberg-style bucket(N, col) transform."""
    digest = hashlib.md5(str(value).encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big") % int(num_buckets)


def truncate_transform(value: str, width: int = 2) -> str:
    """Deterministic Iceberg-style truncate(L, col) transform."""
    return str(value)[: int(width)]


class DeterministicMrlEmbedder:
    """Deterministic hash-vector test double; no Qwen model or semantic embedding is loaded."""

    MAX_DIM = 1024

    def __init__(self, model_id: str = "Qwen3-Embedding-0.6B-LocalZeroKey") -> None:
        self.model_id = model_id
        self.call_count = 0
        self.embedded_texts: List[str] = []

    def reset_counter(self) -> None:
        self.call_count = 0
        self.embedded_texts.clear()

    def embed(self, text: str, dimension: int = 64) -> List[float]:
        dim = int(dimension)
        if dim < 32 or dim > self.MAX_DIM:
            raise ValueError(f"MRL dimension must be between 32 and {self.MAX_DIM}, got {dim}")

        self.call_count += 1
        self.embedded_texts.append(text)

        # Deterministic full 1024-d representation derived from token hashes (prefix slicing for an MRL-shaped deterministic test double)
        full_vec = np.zeros(self.MAX_DIM, dtype=np.float64)
        tokens = text.lower().strip().split() or ["<empty>"]
        for tok in tokens:
            h = hashlib.sha256(tok.encode("utf-8")).digest()
            seed = int.from_bytes(h[:4], "big")
            rng = np.random.default_rng(seed)
            full_vec += rng.standard_normal(self.MAX_DIM)

        sliced = full_vec[:dim]
        norm = float(np.linalg.norm(sliced))
        if norm > 0.0:
            sliced = sliced / norm
        return [round(float(x), 6) for x in sliced]


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def _write_jsonl(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    content = "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in rows)
    path.write_text(content + ("\n" if content else ""), encoding="utf-8")


def _read_snapshot_rows_from_metadata(
    table_dir: Path,
    metadata: Dict[str, Any],
    snapshot_id: Optional[int] = None,
) -> List[Dict[str, Any]]:
    target_snap_id = snapshot_id if snapshot_id is not None else metadata.get("current-snapshot-id")
    if target_snap_id is None:
        return []

    snap = next((s for s in metadata.get("snapshots", []) if s["snapshot-id"] == target_snap_id), None)
    if snap is None:
        raise KeyError(f"Snapshot {target_snap_id} not found (may have been expired)")

    manifest_list = json.loads((table_dir / snap["manifest-list"]).read_text(encoding="utf-8"))
    deleted_row_ids_by_file: Dict[str, Set[int]] = {}
    deleted_positions_by_file: Dict[str, Set[int]] = {}
    data_entries: List[Dict[str, Any]] = []

    for m_ref in manifest_list.get("manifests", []):
        manifest = json.loads((table_dir / m_ref["manifest_path"]).read_text(encoding="utf-8"))
        for entry in manifest.get("entries", []):
            kind = entry.get("content", "data")
            if kind == "data":
                data_entries.append(entry)
            elif kind == "position_deletes":
                del_rows = _read_jsonl(table_dir / entry["file_path"])
                for dr in del_rows:
                    deleted_positions_by_file.setdefault(dr["file_path"], set()).add(int(dr["pos"]))
            elif kind == "deletion_vector":
                dv = json.loads((table_dir / entry["file_path"]).read_text(encoding="utf-8"))
                target_file = dv["referenced_data_file"]
                deleted_row_ids_by_file.setdefault(target_file, set()).update(
                    int(rid) for rid in dv.get("deleted_row_ids", [])
                )

    result: List[Dict[str, Any]] = []
    for entry in data_entries:
        rel_path = entry["file_path"]
        deleted_rids = deleted_row_ids_by_file.get(rel_path, set())
        for pos, row in enumerate(_read_jsonl(table_dir / rel_path)):
            rid = row.get("_row_id")
            if rid is not None and int(rid) in deleted_rids:
                continue
            if pos in deleted_positions_by_file.get(rel_path, set()):
                continue
            result.append(row)
    return result


class DirectPathTableReader:
    """Simulates direct file-path reading (e.g., DuckDB iceberg_scan(path) — READ-ONLY)."""

    def __init__(self, metadata_file_path: Path) -> None:
        self.metadata_file_path = Path(metadata_file_path)
        self.table_dir = self.metadata_file_path.parent.parent

    def read_rows(self, snapshot_id: Optional[int] = None) -> List[Dict[str, Any]]:
        metadata = json.loads(self.metadata_file_path.read_text(encoding="utf-8"))
        return _read_snapshot_rows_from_metadata(self.table_dir, metadata, snapshot_id=snapshot_id)

    def write_rows(self, rows: List[Dict[str, Any]]) -> None:
        _ = rows
        raise PermissionError(
            "Direct path access is READ-ONLY: atomic writes require attaching via LocalIcebergCatalog."
        )


class LocalIcebergTable:
    """Catalog-managed educational table simulating selected v2/v3 concepts."""

    def __init__(self, catalog: "LocalIcebergCatalog", table_name: str, table_dir: Path) -> None:
        self.catalog = catalog
        self.table_name = table_name
        self.table_dir = table_dir

    def _load_metadata(self) -> Tuple[int, Path, Dict[str, Any]]:
        entry = self.catalog.get_table_pointer(self.table_name)
        meta_path = Path(entry["metadata_path"])
        return int(entry["version"]), meta_path, json.loads(meta_path.read_text(encoding="utf-8"))

    @property
    def metadata_path(self) -> Path:
        _, meta_path, _ = self._load_metadata()
        return meta_path

    @property
    def current_snapshot_id(self) -> Optional[int]:
        _, _, meta = self._load_metadata()
        return meta.get("current-snapshot-id")

    @property
    def format_version(self) -> int:
        _, _, meta = self._load_metadata()
        return int(meta.get("format-version", 2))

    def list_snapshots(self) -> List[Dict[str, Any]]:
        _, _, meta = self._load_metadata()
        return list(meta.get("snapshots", []))

    def _commit_metadata(self, expected_version: int, new_meta: Dict[str, Any]) -> Path:
        new_version = expected_version + 1
        # Each attempt owns its immutable metadata file, including rejected attempts.
        meta_path = self.table_dir / "metadata" / f"v{new_version}-{uuid.uuid4().hex}.metadata.json"
        meta_path.parent.mkdir(parents=True, exist_ok=True)
        with meta_path.open("x", encoding="utf-8") as handle:
            json.dump(new_meta, handle, indent=2, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            self.catalog.compare_and_swap(self.table_name, expected_version, new_version, meta_path)
        except Exception:
            meta_path.unlink(missing_ok=True)
            raise
        return meta_path

    def _next_snapshot_id(self, meta: Dict[str, Any]) -> int:
        existing_ids = [int(s["snapshot-id"]) for s in meta.get("snapshots", [])]
        return (max(existing_ids) + 1) if existing_ids else 1001

    def _current_manifest_refs(self, meta: Dict[str, Any]) -> List[Dict[str, Any]]:
        cur_id = meta.get("current-snapshot-id")
        if cur_id is None:
            return []
        snap = next((s for s in meta["snapshots"] if s["snapshot-id"] == cur_id), None)
        if snap is None:
            return []
        ml = json.loads((self.table_dir / snap["manifest-list"]).read_text(encoding="utf-8"))
        return list(ml.get("manifests", []))

    def _partition_summary_for_rows(self, rows: List[Dict[str, Any]], meta: Dict[str, Any]) -> Dict[str, Any]:
        spec = meta.get("partition-spec") or {}
        if not spec or not rows:
            return {}
        buckets = sorted(
            {
                bucket_transform(r["depot_id"], spec.get("depot_buckets", 4))
                for r in rows
                if "depot_id" in r
            }
        )
        prefixes = sorted(
            {
                truncate_transform(r["region"], spec.get("region_truncate", 2))
                for r in rows
                if "region" in r
            }
        )
        return {"depot_buckets": buckets, "region_prefixes": prefixes}

    def append_rows(self, rows: List[Dict[str, Any]]) -> Tuple[int, Path]:
        """Append immutable data file and atomically commit a new snapshot via Catalog CAS."""
        version, _, meta = self._load_metadata()
        next_rid = int(meta.get("next-row-id", 1))
        stamped_rows: List[Dict[str, Any]] = []
        for r in rows:
            copy_r = dict(r)
            if "_row_id" not in copy_r:
                copy_r["_row_id"] = next_rid
                next_rid += 1
            stamped_rows.append(copy_r)

        file_uid = uuid.uuid4().hex[:10]
        rel_data_path = f"data/part-{file_uid}.jsonl"
        abs_data_path = self.table_dir / rel_data_path
        _write_jsonl(abs_data_path, stamped_rows)

        part_summary = self._partition_summary_for_rows(stamped_rows, meta)
        chunk_ids = [str(r.get("chunk_id", "")) for r in stamped_rows]
        manifest_rel = f"metadata/manifest-{file_uid}.json"
        manifest_doc = {
            "manifest_id": file_uid,
            "format_version": meta["format-version"],
            "entries": [
                {
                    "content": "data",
                    "file_path": rel_data_path,
                    "record_count": len(stamped_rows),
                    "partition": part_summary,
                    "min_chunk_id": min(chunk_ids) if chunk_ids else "",
                    "max_chunk_id": max(chunk_ids) if chunk_ids else "",
                }
            ],
        }
        (self.table_dir / manifest_rel).write_text(
            json.dumps(manifest_doc, indent=2, ensure_ascii=False), encoding="utf-8"
        )

        new_snap_id = self._next_snapshot_id(meta)
        manifest_refs = self._current_manifest_refs(meta)
        manifest_refs.append(
            {
                "manifest_path": manifest_rel,
                "added_snapshot_id": new_snap_id,
                "partition": part_summary,
            }
        )

        ml_rel = f"metadata/snap-{new_snap_id}-{uuid.uuid4().hex}-manifest-list.json"
        (self.table_dir / ml_rel).write_text(
            json.dumps({"snapshot-id": new_snap_id, "manifests": manifest_refs}, indent=2),
            encoding="utf-8",
        )

        meta["next-row-id"] = next_rid
        meta["current-snapshot-id"] = new_snap_id
        meta["snapshots"].append(
            {
                "snapshot-id": new_snap_id,
                "timestamp-ms": int(time.time() * 1000),
                "format-version": meta["format-version"],
                "manifest-list": ml_rel,
                "summary": {"operation": "append", "added-records": len(stamped_rows)},
            }
        )
        self._commit_metadata(version, meta)
        return new_snap_id, abs_data_path

    def replace_rows_by_key(self, new_rows: List[Dict[str, Any]], key_field: str = "chunk_id") -> int:
        """Create a new snapshot where rows matching `key_field` are replaced (immutable zero-copy for untouched files)."""
        version, _, meta = self._load_metadata()
        existing_rows = _read_snapshot_rows_from_metadata(self.table_dir, meta)
        incoming_map = {str(r[key_field]): dict(r) for r in new_rows}

        merged_rows: List[Dict[str, Any]] = []
        seen_keys: Set[str] = set()
        next_rid = int(meta.get("next-row-id", 1))
        for r in existing_rows:
            k = str(r[key_field])
            if k in incoming_map:
                updated = dict(incoming_map[k])
                updated["_row_id"] = next_rid
                next_rid += 1
                merged_rows.append(updated)
            else:
                merged_rows.append(r)
            seen_keys.add(k)

        for k, row in incoming_map.items():
            if k not in seen_keys:
                added = dict(row)
                added["_row_id"] = next_rid
                next_rid += 1
                merged_rows.append(added)

        file_uid = uuid.uuid4().hex[:10]
        rel_data_path = f"data/part-{file_uid}.jsonl"
        _write_jsonl(self.table_dir / rel_data_path, merged_rows)

        part_summary = self._partition_summary_for_rows(merged_rows, meta)
        manifest_rel = f"metadata/manifest-{file_uid}.json"
        manifest_doc = {
            "manifest_id": file_uid,
            "format_version": meta["format-version"],
            "entries": [
                {
                    "content": "data",
                    "file_path": rel_data_path,
                    "record_count": len(merged_rows),
                    "partition": part_summary,
                }
            ],
        }
        (self.table_dir / manifest_rel).write_text(
            json.dumps(manifest_doc, indent=2, ensure_ascii=False), encoding="utf-8"
        )

        new_snap_id = self._next_snapshot_id(meta)
        ml_rel = f"metadata/snap-{new_snap_id}-{uuid.uuid4().hex}-manifest-list.json"
        (self.table_dir / ml_rel).write_text(
            json.dumps(
                {
                    "snapshot-id": new_snap_id,
                    "manifests": [
                        {
                            "manifest_path": manifest_rel,
                            "added_snapshot_id": new_snap_id,
                            "partition": part_summary,
                        }
                    ],
                },
                indent=2,
            ),
            encoding="utf-8",
        )

        meta["next-row-id"] = next_rid
        meta["current-snapshot-id"] = new_snap_id
        meta["snapshots"].append(
            {
                "snapshot-id": new_snap_id,
                "timestamp-ms": int(time.time() * 1000),
                "format-version": meta["format-version"],
                "manifest-list": ml_rel,
                "summary": {"operation": "overwrite", "total-records": len(merged_rows)},
            }
        )
        self._commit_metadata(version, meta)
        return new_snap_id

    def logical_delete(self, chunk_ids: List[str]) -> int:
        """Logical DELETE: hides `chunk_ids` from the new snapshot WITHOUT deleting prior snapshots or physical files."""
        version, _, meta = self._load_metadata()
        target_set = set(chunk_ids)
        cur_refs = self._current_manifest_refs(meta)
        new_snap_id = self._next_snapshot_id(meta)
        uid = uuid.uuid4().hex[:10]

        if int(meta["format-version"]) >= 3:
            # Iceberg v3: write a Puffin Deletion Vector sidecar file per affected data file
            dv_entries: List[Dict[str, Any]] = []
            for m_ref in cur_refs:
                manifest = json.loads((self.table_dir / m_ref["manifest_path"]).read_text(encoding="utf-8"))
                for entry in manifest.get("entries", []):
                    if entry.get("content", "data") != "data":
                        continue
                    data_rel = entry["file_path"]
                    matched_rids = [
                        int(r["_row_id"])
                        for r in _read_jsonl(self.table_dir / data_rel)
                        if r.get("chunk_id") in target_set and "_row_id" in r
                    ]
                    if matched_rids:
                        dv_rel = f"puffin/dv-{uid}-{len(dv_entries)}.json"
                        dv_abs = self.table_dir / dv_rel
                        dv_abs.parent.mkdir(parents=True, exist_ok=True)
                        dv_abs.write_text(
                            json.dumps(
                                {
                                    "format": "iceberg-v3-puffin-dv",
                                    "referenced_data_file": data_rel,
                                    "deleted_row_ids": matched_rids,
                                },
                                indent=2,
                            ),
                            encoding="utf-8",
                        )
                        dv_entries.append(
                            {
                                "content": "deletion_vector",
                                "file_path": dv_rel,
                                "referenced_data_file": data_rel,
                                "deleted_count": len(matched_rids),
                            }
                        )

            dv_manifest_rel = f"metadata/manifest-dv-{uid}.json"
            (self.table_dir / dv_manifest_rel).write_text(
                json.dumps({"manifest_id": f"dv-{uid}", "format_version": 3, "entries": dv_entries}, indent=2),
                encoding="utf-8",
            )
            new_refs = list(cur_refs) + [
                {"manifest_path": dv_manifest_rel, "added_snapshot_id": new_snap_id, "partition": {}}
            ]
        else:
            # Iceberg v2: drop manifests whose data file contains ONLY deleted rows (so prior snapshot still points to it!)
            # and for mixed files emit a positional delete file.
            new_refs: List[Dict[str, Any]] = []
            remaining_mixed_deletes: List[Dict[str, Any]] = []
            for m_ref in cur_refs:
                manifest = json.loads((self.table_dir / m_ref["manifest_path"]).read_text(encoding="utf-8"))
                all_deleted_in_manifest = True
                has_data = False
                for entry in manifest.get("entries", []):
                    if entry.get("content", "data") != "data":
                        continue
                    has_data = True
                    rows_in_file = _read_jsonl(self.table_dir / entry["file_path"])
                    file_ids = {r.get("chunk_id") for r in rows_in_file}
                    if not file_ids.issubset(target_set):
                        all_deleted_in_manifest = False
                        remaining_mixed_deletes.extend(
                            {"file_path": entry["file_path"], "pos": pos}
                            for pos, row in enumerate(rows_in_file)
                            if row.get("chunk_id") in target_set
                        )
                if not (has_data and all_deleted_in_manifest):
                    new_refs.append(m_ref)

            if remaining_mixed_deletes:
                del_rel = f"data/pos-delete-{uid}.jsonl"
                _write_jsonl(self.table_dir / del_rel, remaining_mixed_deletes)
                del_manifest_rel = f"metadata/manifest-del-{uid}.json"
                (self.table_dir / del_manifest_rel).write_text(
                    json.dumps(
                        {
                            "manifest_id": f"del-{uid}",
                            "format_version": 2,
                            "entries": [{"content": "position_deletes", "file_path": del_rel}],
                        },
                        indent=2,
                    ),
                    encoding="utf-8",
                )
                new_refs.append({"manifest_path": del_manifest_rel, "added_snapshot_id": new_snap_id, "partition": {}})

        ml_rel = f"metadata/snap-{new_snap_id}-{uuid.uuid4().hex}-manifest-list.json"
        (self.table_dir / ml_rel).write_text(
            json.dumps({"snapshot-id": new_snap_id, "manifests": new_refs}, indent=2),
            encoding="utf-8",
        )
        meta["current-snapshot-id"] = new_snap_id
        meta["snapshots"].append(
            {
                "snapshot-id": new_snap_id,
                "timestamp-ms": int(time.time() * 1000),
                "format-version": meta["format-version"],
                "manifest-list": ml_rel,
                "summary": {"operation": "delete", "deleted-chunk-ids": sorted(target_set)},
            }
        )
        self._commit_metadata(version, meta)
        return new_snap_id

    def read_rows(self, snapshot_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """Read-only query (supports Time Travel via snapshot_id WITHOUT mutating current_snapshot_id)."""
        _, _, meta = self._load_metadata()
        return _read_snapshot_rows_from_metadata(self.table_dir, meta, snapshot_id=snapshot_id)

    def rollback_to_snapshot(self, target_snapshot_id: int) -> int:
        """Explicit catalog commit changing current-snapshot-id back to an existing snapshot."""
        version, _, meta = self._load_metadata()
        if not any(s["snapshot-id"] == target_snapshot_id for s in meta.get("snapshots", [])):
            raise KeyError(f"Cannot rollback: snapshot {target_snapshot_id} does not exist")
        meta["current-snapshot-id"] = int(target_snapshot_id)
        self._commit_metadata(version, meta)
        return int(target_snapshot_id)

    def expire_snapshots(self, keep_last: int = 1) -> List[int]:
        """Remove older snapshots from metadata (does NOT unlink physical data files until remove_orphan_files)."""
        version, _, meta = self._load_metadata()
        snaps = meta.get("snapshots", [])
        if keep_last < 1:
            raise ValueError("keep_last must be >= 1")
        if len(snaps) <= keep_last:
            return []
        expired = snaps[:-keep_last]
        kept = snaps[-keep_last:]
        expired_ids = [int(s["snapshot-id"]) for s in expired]
        meta["snapshots"] = kept
        if meta["current-snapshot-id"] not in {s["snapshot-id"] for s in kept}:
            meta["current-snapshot-id"] = kept[-1]["snapshot-id"]
        self._commit_metadata(version, meta)
        return expired_ids

    def remove_orphan_files(self) -> List[str]:
        """Physically unlink data & Puffin files on disk no longer referenced by any live snapshot."""
        _, _, meta = self._load_metadata()
        referenced: Set[str] = set()
        for snap in meta.get("snapshots", []):
            ml_path = self.table_dir / snap["manifest-list"]
            if not ml_path.exists():
                continue
            ml = json.loads(ml_path.read_text(encoding="utf-8"))
            for m_ref in ml.get("manifests", []):
                m_path = self.table_dir / m_ref["manifest_path"]
                if not m_path.exists():
                    continue
                manifest = json.loads(m_path.read_text(encoding="utf-8"))
                for entry in manifest.get("entries", []):
                    referenced.add(entry["file_path"])

        removed: List[str] = []
        for sub in ("data", "puffin"):
            sub_dir = self.table_dir / sub
            if not sub_dir.exists():
                continue
            for f in sorted(sub_dir.glob("*")):
                rel = f"{sub}/{f.name}"
                if rel not in referenced:
                    f.unlink()
                    removed.append(rel)
        return removed

    def upgrade_to_v3(self) -> int:
        """Upgrade table format-version from 2 -> 3 (enabling Puffin Deletion Vectors & _row_id lineage)."""
        version, _, meta = self._load_metadata()
        meta["format-version"] = 3
        meta["row-lineage-enabled"] = True
        self._commit_metadata(version, meta)
        return 3

    def explain_pruning(
        self,
        region_prefix: Optional[str] = None,
        depot_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Manifest-level partition pruning plan using bucket(N, depot_id) & truncate(L, region)."""
        _, _, meta = self._load_metadata()
        spec = meta.get("partition-spec") or {}
        target_bucket = (
            bucket_transform(depot_id, spec.get("depot_buckets", 4)) if depot_id is not None else None
        )
        target_prefix = (
            truncate_transform(region_prefix, spec.get("region_truncate", 2))
            if region_prefix is not None
            else None
        )

        cur_refs = self._current_manifest_refs(meta)
        total_files = 0
        files_scanned = 0
        files_pruned = 0
        matched_rows: List[Dict[str, Any]] = []

        for m_ref in cur_refs:
            manifest = json.loads((self.table_dir / m_ref["manifest_path"]).read_text(encoding="utf-8"))
            for entry in manifest.get("entries", []):
                if entry.get("content", "data") != "data":
                    continue
                total_files += 1
                part = entry.get("partition") or {}
                bucket_ok = (
                    target_bucket is None
                    or not part.get("depot_buckets")
                    or target_bucket in part["depot_buckets"]
                )
                prefix_ok = (
                    target_prefix is None
                    or not part.get("region_prefixes")
                    or target_prefix in part["region_prefixes"]
                )
                if bucket_ok and prefix_ok:
                    files_scanned += 1
                    for r in _read_jsonl(self.table_dir / entry["file_path"]):
                        if depot_id is not None and r.get("depot_id") != depot_id:
                            continue
                        if region_prefix is not None and not str(r.get("region", "")).startswith(target_prefix):
                            continue
                        matched_rows.append(r)
                else:
                    files_pruned += 1

        return {
            "total_files": total_files,
            "files_scanned": files_scanned,
            "files_pruned": files_pruned,
            "matched_rows": matched_rows,
        }


class LocalIcebergCatalog:
    """REST-style local catalog control plane managing atomic table commit pointers."""

    def __init__(self, warehouse_dir: Path) -> None:
        self.warehouse_dir = Path(warehouse_dir)
        self.warehouse_dir.mkdir(parents=True, exist_ok=True)
        self.catalog_file = self.warehouse_dir / "catalog.json"
        self.lock_file = self.warehouse_dir / "catalog.lock"
        with _catalog_lock(self.lock_file):
            if not self.catalog_file.exists():
                self._write_catalog({"tables": {}})

    def _read_catalog(self) -> Dict[str, Any]:
        return json.loads(self.catalog_file.read_text(encoding="utf-8"))

    def _write_catalog(self, doc: Dict[str, Any]) -> None:
        # Callers hold the writer lock; readers see either the old or the new document.
        temporary = self.warehouse_dir / f".catalog-{uuid.uuid4().hex}.tmp"
        try:
            with temporary.open("x", encoding="utf-8") as handle:
                json.dump(doc, handle, indent=2, ensure_ascii=False)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.catalog_file)
        finally:
            temporary.unlink(missing_ok=True)

    def create_table(
        self,
        table_name: str,
        format_version: int = 2,
        partition_spec: Optional[Dict[str, Any]] = None,
    ) -> LocalIcebergTable:
        with _catalog_lock(self.lock_file):
            if table_name in self._read_catalog()["tables"]:
                raise ValueError(f"Table already exists: {table_name}")
            parts = table_name.split(".")
            table_dir = self.warehouse_dir.joinpath(*parts)
            (table_dir / "metadata").mkdir(parents=True, exist_ok=True)
            (table_dir / "data").mkdir(parents=True, exist_ok=True)

            meta_path = table_dir / "metadata" / "v1.metadata.json"
            init_meta = {
                "format-version": int(format_version),
                "table-uuid": str(uuid.uuid4()),
                "location": str(table_dir),
                "current-snapshot-id": None,
                "next-row-id": 1,
                "partition-spec": partition_spec or {},
                "snapshots": [],
            }
            meta_path.write_text(json.dumps(init_meta, indent=2), encoding="utf-8")

            doc = self._read_catalog()
            doc["tables"][table_name] = {
                "table_dir": str(table_dir),
                "metadata_path": str(meta_path),
                "version": 1,
            }
            self._write_catalog(doc)
            return LocalIcebergTable(self, table_name, table_dir)

    def get_table_pointer(self, table_name: str) -> Dict[str, Any]:
        doc = self._read_catalog()
        if table_name not in doc["tables"]:
            raise KeyError(f"Table '{table_name}' not found in catalog")
        return doc["tables"][table_name]

    def load_table(self, table_name: str) -> LocalIcebergTable:
        entry = self.get_table_pointer(table_name)
        return LocalIcebergTable(self, table_name, Path(entry["table_dir"]))

    def compare_and_swap(self, table_name: str, expected_version: int, new_version: int, new_metadata_path: Path) -> None:
        with _catalog_lock(self.lock_file):
            doc = self._read_catalog()
            cur = doc["tables"][table_name]
            if int(cur["version"]) != int(expected_version):
                raise RuntimeError(
                    f"Optimistic concurrency conflict on {table_name}: expected v{expected_version}, found v{cur['version']}"
                )
            if int(new_version) != int(expected_version) + 1:
                raise ValueError("A catalog commit must advance exactly one metadata version")
            if not Path(new_metadata_path).is_file():
                raise FileNotFoundError(new_metadata_path)
            cur["version"] = int(new_version)
            cur["metadata_path"] = str(new_metadata_path)
            self._write_catalog(doc)
