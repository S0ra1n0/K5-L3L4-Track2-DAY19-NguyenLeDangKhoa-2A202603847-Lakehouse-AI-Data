# Hướng Dẫn Thực Hành Chi Tiết (Student Guide) — LAB 19: Lakehouse & AI Data Management

> **Thời lượng Lab:** `15:45 – 17:35` (110 phút) — Thứ Năm 03/12, Phòng H201 & H202
> **Cấu trúc thời gian:** **Core Tasks (M1–M5): ≤ 95 phút (Bắt buộc để Pass)** · **Setup: 2 phút · Buffer tự kiểm tra: 13 phút** · **Stretch Task (S1): Nâng cấp Iceberg v2 → v3 & đối chiếu DuckDB SQL**
> **Bài cá nhân. File bài làm chính:** `lab/src/template.py` (không sửa `lakehouse_engine.py`) · **Notebook tương tác:** `lab/src/lab19_lakehouse_walkthrough.ipynb`
> **Lưu ý Zero-Key:** Bài demo Google Cloud Skills Boost **`GSP1040`** (BigLake) lúc `15:05–15:20` chỉ dành cho **Giảng viên trình diễn trực tiếp**; bạn **KHÔNG cần tài khoản Google Cloud hay bất kỳ API key nào** để hoàn thành LAB 19 và chạy các test core và stretch trên laptop!

---

## Bước 0 — Bắt đầu từ root (2 phút)

Root là thư mục chứa README.md, docs, lab và report. Cài dependency bằng `python -m pip install -r lab/config/requirements.txt`, chạy `python lab/src/template.py`, rồi chạy `python lab/tools/test_lab.py lab/tests/autograder -q`. Smoke phải không crash; 10 test chức năng ban đầu chưa đạt vì TODO chưa được làm. Không dùng kết quả mẫu của đề làm bằng chứng đã chạy.

## Milestone 1 (CORE · 25 phút · 15:47–16:12 · TRỌNG TÂM #1): Time-Travel Proof & Run Manifest

### Mục tiêu
Tái hiện sự cố trả lời sai chính sách COD của Trợ lý Vận hành LogiX-VN: nâng bảng từ chính sách v1 (`1.5%`) lên v2 (`2.0%`), sau đó đọc **`run_manifest.json`** để dựng lại chính xác 100% đầu vào index ngày hôm qua mà **không làm rollback bảng hiện tại**.

### Hướng dẫn từng bước (`TODO 1` & `TODO 2`)
1. **`build_run_manifest(...)` (`TODO 1`):**
   - Trả về một dictionary JSON hợp lệ chứa đầy đủ các trường bắt buộc của hợp đồng tái lập:
     `run_id`, `table` (`table_name`), `snapshot_id` (kiểu `int`), `model_id`, `dimension` (kiểu `int`), `prompt_version`, `index_version`.
2. **`run_time_travel_proof(warehouse_dir)` (`TODO 2`):**
   - Xác định thư mục `base_dir = Path(warehouse_dir)` (nếu `None`, tạo thư mục tạm bằng `tempfile.mkdtemp()`).
   - Khởi tạo `catalog = LocalIcebergCatalog(base_dir)` và tạo bảng `table = catalog.create_table("logix.policy_chunks", format_version=2)`.
   - Đọc `RAW_DATA_DIR / "logix_corpus_v1.json"`, gắn `r["chunk_hash"] = compute_chunk_hash(r["text"])` cho từng chunk, gọi `snap_v1, _ = table.append_rows(v1_rows)`.
   - Gọi `build_run_manifest("run-20261202-1610-001", "logix.policy_chunks", snap_v1)` và ghi xuống tệp `manifest_path = base_dir / "run_manifest.json"`.
   - Đọc `RAW_DATA_DIR / "logix_corpus_v2_update.json"` (cũng gắn `chunk_hash` cho từng chunk) và gọi `snap_v2 = table.replace_rows_by_key(v2_rows, key_field="chunk_id")`.
   - **Bước Time Travel:** Đọc ngược `manifest_path` từ đĩa bằng `json.loads(...)`, gọi `historical_rows = table.read_rows(snapshot_id=loaded_manifest["snapshot_id"])`, và đọc song song `latest_rows = table.read_rows()`.
   - Trích xuất đoạn text của `CHUNK-COD-01A` ở cả hai bản (`historical_cod_text` chứa `"1.5%"`, `latest_cod_text` chứa `"2.0%"`), kiểm tra `table.current_snapshot_id == snap_v2` (chứng minh Time Travel không rollback bảng!), và trả về đủ 8 khóa theo docstring.

### Kiểm chứng Milestone 1
```bash
python lab/tools/test_lab.py lab/tests/autograder/test_lab.py -k "m1" -v
```
Kỳ vọng: **2/2 PASSED**.

---

## Milestone 2 (CORE · 15 phút · 16:12–16:27): Direct Path (Read-Only) vs. Catalog Read/Write

### Mục tiêu
Chứng minh rạch ròi vai trò Control Plane của Catalog: đọc trực tiếp bằng đường dẫn `metadata.json` (`DirectPathTableReader`) chỉ đọc được và **chặn mọi lệnh ghi**, trong khi đi qua `LocalIcebergCatalog` cho phép ghi atomic tạo snapshot mới.

### Hướng dẫn từng bước (`TODO 3` — `run_direct_vs_catalog_drill`)
1. Tạo `LocalIcebergCatalog(base_dir)`, tạo bảng `"logix.policy_chunks"` và nạp 8 chunks từ `logix_corpus_v1.json` → lưu `snap_before`.
2. **Đọc trực tiếp theo path:**
   - Khởi tạo `direct_reader = DirectPathTableReader(table.metadata_path)`.
   - Đọc `direct_rows = direct_reader.read_rows()` (`direct_read_count == 8`).
   - Thử gọi `direct_reader.write_rows([{"chunk_id": "X", "text": "fail"}])` bên trong `try ... except PermissionError:` để ghi nhận `direct_write_blocked = True`.
3. **Đọc & ghi qua Catalog:**
   - Mở lại bảng bằng `cat_table = catalog.load_table("logix.policy_chunks")`.
   - Gọi `snap_after, _ = cat_table.append_rows([extra_chunk])` để thêm 1 chunk mới.
   - Đọc lại `after_rows = cat_table.read_rows()` (`catalog_count_after_write == 9`) và kiểm tra `catalog_snapshot_advanced = (snap_after > snap_before)`.

### Kiểm chứng Milestone 2
```bash
python lab/tools/test_lab.py lab/tests/autograder/test_lab.py -k "m2" -v
```
Kỳ vọng: **1/1 PASSED**.

---

## Milestone 3 (CORE · 20 phút · 16:27–16:47 · TRỌNG TÂM #2): Delete-But-Still-There

### Mục tiêu
Chứng minh bằng `Path.exists()` trên ổ đĩa thực tế rằng `DELETE` chỉ xóa logic ở snapshot mới nhất; tài liệu thu hồi `CHUNK-RECALL-01` vẫn đọc được ở snapshot cũ và file vật lý vẫn nằm trên đĩa cho tới khi chạy đủ **`expire_snapshots(keep_last=1)`** + **`remove_orphan_files()`**.

### Hướng dẫn từng bước (`TODO 4` — `run_delete_but_still_there_drill`)
1. Tạo bảng `"logix.policy_chunks"`, nạp 8 chunks từ `logix_corpus_v1.json`.
2. Nạp riêng `RAW_DATA_DIR / "logix_recalled_chunk.json"` trong **một commit riêng** để nó nằm trong tệp vật lý `recall_file`:
   ```python
   snap_before_delete, recall_file = table.append_rows(recalled_rows)
   ```
3. **Pha 1 — Logical DELETE:** Gọi `table.logical_delete(["CHUNK-RECALL-01"])`. Kiểm tra:
   - `present_in_latest`: `"CHUNK-RECALL-01"` có còn trong `table.read_rows()` không? (`False`)
   - `present_in_prior_snapshot`: `"CHUNK-RECALL-01"` có còn trong `table.read_rows(snapshot_id=snap_before_delete)` không? (`True`!)
   - `physical_file_exists_after_delete = recall_file.exists()` (`True`!)
4. **Pha 2 — Expire Snapshots:** Gọi `table.expire_snapshots(keep_last=1)`.
   - Thử đọc `table.read_rows(snapshot_id=snap_before_delete)` trong `try ... except KeyError:` → xác nhận `prior_snapshot_readable_after_expire = False`.
   - Kiểm tra `physical_file_exists_after_expire_before_orphan = recall_file.exists()` (vẫn `True` vì chưa chạy orphan cleanup!).
5. **Pha 3 — Orphan Cleanup:** Gọi `removed_orphans = table.remove_orphan_files()`.
   - Kiểm tra `physical_file_exists_after_orphan_cleanup = recall_file.exists()` → lúc này mới thật sự là **`False`**!

### Kiểm chứng Milestone 3
```bash
python lab/tools/test_lab.py lab/tests/autograder/test_lab.py -k "m3" -v
```
Kỳ vọng: **2/2 PASSED**.

---

## Milestone 4 (CORE · 25 phút · 16:47–17:12 · TRỌNG TÂM #3): Hash-Keyed Incremental Re-Embed

### Mục tiêu
Chứng minh khi sửa 1 trong 4 tài liệu (chỉ 2 trong 8 chunks đổi `content_hash`), hệ thống chỉ gọi embedder **đúng 2 lần**, và khi nâng cấp chiều MRL từ `64` lên `128`, cả hai tập vector cùng tồn tại song song dưới khóa `(chunk_hash, model_id, dimension)`.

### Hướng dẫn từng bước (`TODO 5` — `reembed_incremental`)
1. Tạo tập khóa đã có:
   ```python
   seen_keys = {
       (str(row["chunk_hash"]), str(row["model_id"]), int(row["dimension"]))
       for row in existing_embeddings
   }
   ```
2. Sao chép toàn bộ dòng cũ sang danh sách kết quả `output = list(existing_embeddings)` (**TUYỆT ĐỐI KHÔNG** tạo danh sách rỗng làm mất vector cũ khi cutover!).
3. Duyệt từng `chunk` trong `chunks`:
   - Lấy `c_hash = chunk.get("chunk_hash") or compute_chunk_hash(chunk["text"])`.
   - Tạo khóa `key = (str(c_hash), str(model_id), int(dimension))`.
   - Nếu `key in seen_keys`: `continue` (tái sử dụng vector cũ, **không gọi `embedder.embed()`**!).
   - Nếu chưa có: gọi `vec = embedder.embed(chunk["text"], dimension=int(dimension))`, thêm bản ghi mới vào `output` và thêm `key` vào `seen_keys`.
4. Trả về `output`. Hàm `run_hash_keyed_reembed_drill()` đã được nối sẵn cho bạn để kiểm tra cả 3 lượt (`initial=8`, `incremental=2`, `cutover_dim128=8`, tổng `18` dòng).

### Kiểm chứng Milestone 4
```bash
python lab/tools/test_lab.py lab/tests/autograder/test_lab.py -k "m4" -v
```
Kỳ vọng: **2/2 PASSED**.

---

## Milestone 5 (CORE · 10 phút · 17:12–17:22): Partition Pruning (`bucket` + `truncate`)

### Mục tiêu
Tổ chức bảng theo phân vùng `bucket(4, depot_id)` và `truncate(2, region)` để truy vấn lọc `HN-CG` bỏ qua ít nhất 2 trong 4 data files ngay ở tầng Manifest.

### Hướng dẫn từng bước (`TODO 6` — `run_partition_pruning_drill`)
1. Tạo bảng `"logix.policy_chunks_partitioned"` với `partition_spec={"depot_buckets": 4, "region_truncate": 2}`.
2. Nhóm 8 chunks từ `logix_corpus_v1.json` theo `depot_id` (4 nhóm: `HN-CG`, `HN-DD`, `SG-Q1`, `DN-HC`) và gọi `table.append_rows(depot_rows)` cho từng nhóm (tạo 4 data files riêng theo từng phân vùng).
3. Gọi `plan = table.explain_pruning(region_prefix="HN", depot_id="HN-CG")` và trả về `total_files`, `files_scanned`, `files_pruned` và `matched_chunk_ids` đã sắp xếp.

### Kiểm chứng Milestone 5
```bash
python lab/tools/test_lab.py lab/tests/autograder/test_lab.py -k "m5" -v
```
Kỳ vọng: **1/1 PASSED**.

---

## ⭐ Stretch Task S1 (Tích Hợp / Nâng Cao · Ngoài Quỹ 95 Phút): Iceberg v2 → v3 Upgrade & DuckDB Parity

### Hướng dẫn (`TODO 7` — `run_v2_to_v3_upgrade_drill`)
1. Tạo bảng `"logix.policy_v2_to_v3"` ở `format_version=2`, nạp 8 chunks từ `logix_corpus_v1.json` → `snap_v2`.
2. Gọi `table.upgrade_to_v3()` (nâng metadata lên `format-version: 3`, bật Row Lineage `_row_id`).
3. Gọi `snap_v3 = table.logical_delete(["CHUNK-SLA-04B"])` — ở v3, engine tự động sinh tệp **sidecar JSON mô phỏng Puffin Deletion Vector** (`puffin/dv-*.json`).
4. Đọc song song `table.read_rows(snapshot_id=snap_v2)` (8 dòng) và `table.read_rows(snapshot_id=snap_v3)` (7 dòng, đều mang `_row_id`), xác minh có ít nhất 1 tệp `puffin/dv-*.json` trên đĩa.
5. Mở thêm [`docs/references/duckdb/iceberg_duckdb_reference.sql`](references/duckdb/iceberg_duckdb_reference.sql) để đối chiếu cú pháp SQL chuẩn của DuckDB Iceberg 1.5.3 (`AT (VERSION => ...)`, `MERGE INTO`, `EXPLAIN`).

### Tổng kiểm tra toàn bộ LAB 19 (17:22–17:35 Buffer (13 phút))
```bash
python lab/tools/test_lab.py lab/tests/autograder/ -m "not stretch" -v
```
**Đích đến core:** 8 test autograder đạt với `python lab/tools/test_lab.py lab/tests/autograder -m "not stretch" -q`. Stretch tùy chọn có 2 test riêng qua `python lab/tools/test_lab.py lab/tests/autograder -m stretch -q`; bỏ qua stretch không chặn 100 điểm core. Chạy lại `lab19_lakehouse_walkthrough.ipynb` nếu muốn xem báo cáo trực quan trước giờ Live Verification lúc `17:35`.


## Lưu bằng chứng và hoàn tất bài nộp

### Lưu log bằng shell đang dùng

PowerShell:

```powershell
python lab/tools/test_lab.py lab/tests/autograder -q -m "not stretch" 2>&1 | Tee-Object -FilePath lab/results/pytest-core.txt
python lab/tools/test_lab.py lab/tests/test_edge_cases.py lab/tests/test_frozen.py -q 2>&1 | Tee-Object -FilePath lab/results/pytest-edge.txt
```

Bash:

```bash
set -o pipefail
python lab/tools/test_lab.py lab/tests/autograder -q -m "not stretch" 2>&1 | tee lab/results/pytest-core.txt
python lab/tools/test_lab.py lab/tests/test_edge_cases.py lab/tests/test_frozen.py -q 2>&1 | tee lab/results/pytest-edge.txt
```

Đọc summary và exit code; Tee-Object/tee chỉ lưu output, không biến test lỗi thành đạt. Khi chọn test không khớp sẽ có deselected, không phải minh chứng đã hoàn thành milestone.

### Giữ manifest do M1 tạo ra

Từ root chạy lệnh sau sau khi hoàn thiện M1. Warehouse được tạo trong thư mục tạm, manifest được sao chép nguyên trạng từ kết quả chạy vào lab/results:

```bash
python -c "import sys,tempfile,shutil; from pathlib import Path; sys.path.insert(0,'lab/src'); import template; result=template.run_time_travel_proof(Path(tempfile.mkdtemp(prefix='lab19_'))); shutil.copyfile(result['manifest_path'],'lab/results/run_manifest.json')"
```

Nếu dùng notebook, mở lab/src/lab19_lakehouse_walkthrough.ipynb bằng kernel đã cài requirements, chạy từ đầu và kiểm tra từng kết quả. Các cell core chạy riêng với stretch; chạy lại kernel tạo warehouse tạm mới. Không nộp output chưa chạy hoặc output chứa đường dẫn/thông tin riêng không cần thiết.

Xem [docs/SUBMISSION.md](SUBMISSION.md) để đặt tên repo/báo cáo và nộp link LMS; [docs/RUBRIC.md](RUBRIC.md) quyết định điểm, [docs/RULES.md](RULES.md) quy định AI và bằng chứng. Hạn nộp 23:59 GMT+7 ngày lab; kiểm tra tại lớp đến 18:00 không thay deadline nộp.

## Đọc hướng dẫn offline và kiểm tra file khóa

Mở [bản HTML](guide/index.html) trực tiếp trên máy, giữ ba file trong guide cùng nhau. Bản HTML có mục lục, tìm nội dung tiếng Việt có/không dấu, sáng/tối, sao chép lệnh, checklist tự theo dõi, mô phỏng và chế độ in. Các mô phỏng chỉ giải thích khái niệm, không chạy code bài làm hoặc tạo log nộp.

Trước khi bắt đầu và trước khi nộp, chạy `python lab/tools/check_frozen.py`. Kết quả FROZEN OK phải có đủ số file được khóa; nếu CHANGED/MISSING/INVALID, khôi phục từ bản đề và báo TA nếu cần. Không sửa lab/config/FROZEN.sha256. Pytest cũng kiểm trước khi thu thập test, nên lỗi FROZEN phải được xử lý trước khi xem lỗi TODO. Quy định điểm 0 khi sửa file khóa để thay đổi phép chấm nằm trong [docs/RULES.md](RULES.md).
