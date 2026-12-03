# Báo cáo cá nhân — Lab 19

## 1. Thông tin

- Họ và tên: Nguyễn Lê Đăng Khoa
- MSSV: 2A202603847
- Lớp: L3B (Track 2)
- Repo bài nộp: https://github.com/S0ra1n0/K5-L3L4-Track2-DAY19-NguyenLeDangKhoa-2A202603847-Lakehouse-AI-Data
- Commit được nộp: 994da2b
- Python, hệ điều hành và phiên bản dependency thực tế: Python 3.12.10, Windows 11, pytest 8.4.2, numpy 2.0.2

## 2. Tóm tắt cách làm

Mô tả cách ghim run manifest, đọc snapshot, xóa logic/vật lý và cập nhật vector theo content hash trong Lab 19. Nêu checkpoint đã hoàn thành và giới hạn của engine JSON/JSONL, embedder bằng hash.

## 3. Kết quả và bằng chứng

Dẫn đến code `../../lab/src/template.py` và log đã tạo trong `../../lab/results`. Không thay hướng dẫn bằng số mẫu của đề nếu chưa chạy ra kết quả đó.

### M1 — Time Travel và Run Manifest

**Bằng chứng**

- Code: [`build_run_manifest`, `run_time_travel_proof`](../../lab/src/template.py) (TODO 1–2, kèm helper `_load_chunks_with_hash`, `_text_of`).
- Commit: `34ceba3` — "M1: time travel proof and run manifest".
- Lệnh kiểm tra: `python lab/tools/test_lab.py lab/tests/autograder -k m1 -q` → `2 passed, 8 deselected`.
- Log: [`lab/results/pytest-core.txt`](../../lab/results/pytest-core.txt) (2 test `test_m1_*` PASSED).
- Manifest: [`lab/results/run_manifest.json`](../../lab/results/run_manifest.json) — `snapshot_id: 1001`, `model_id: Qwen3-Embedding-0.6B-LocalZeroKey`, `dimension: 64`, `prompt_version: ops-assistant-v2.3`, `index_version: cosine-mrl64-v1`.

| Quan sát | Kết quả chạy thật |
|---|---|
| Snapshot sau khi nạp v1 / sau khi cập nhật v2 | `snap_v1 = 1001`, `snap_v2 = 1002` |
| `CHUNK-COD-01A` đọc ở snapshot ghim trong manifest (1001) | "…Phi dich vu COD ap dung la **1.5%** gia tri don hang…" |
| `CHUNK-COD-01A` đọc ở latest | "…Phi dich vu COD cap nhat thanh **2.0%** gia tri don hang…" |
| `current_snapshot_id` sau khi đọc snapshot cũ | `1002` → `read_did_not_rollback = True` |
| Số chunk_hash ở snapshot lịch sử | 8 |

**Giải thích** 

***Run manifest giúp gì khi điều tra câu trả lời sai của trợ lý hôm qua?***

**-> Trả lời:** Trong biên lai (`manifest`), có ghi lại là hôm qua dùng snapshot 1001, mở snapshot 1001 thì thấy 1.5%, còn ở bản latest (snapshot 1002) là 2.0%. Trợ lý trả lời theo đúng dữ liệu đã thấy vào lúc đó. 

***Vì sao phải đọc lại manifest từ đĩa chứ không dùng biến `snap_v1` trong RAM?*** 

**-> Trả lời:** Vì có nhiều người kiểm tra khác nhau vào các thời điểm, họ sẽ đọc biên lai được lưu chứ không có biến trong bộ nhớ chương trình. File `manifest` chính là *bằng chứng* để người khác tái lập lại được.

***Vì sao manifest phải ghim cả model/dimension/prompt/index chứ không chỉ snapshot?***

**-> Trả lời:** Vì khi đổi 1 trong số chúng thì câu trả lời có thể khác. Nên muốn xem thì phải ghi tất cả các đầu vào.

***`read_rows(snapshot_id=...)` khác `rollback_to_snapshot(...)` thế nào?***

**-> Trả lời:** Xem lại phiên bản cũ != Khôi phục về phiên bản cũ, nếu lỡ đưa Table về bản cũ thì khách hàng sẽ bị báo sai giá 1.5%. Output `current_snapshot_after_time_travel = 1002` chứng minh không có khôi phục mà chỉ đọc bảng cũ

**Giới hạn:** đây là engine mô phỏng bằng file JSON, không phải Iceberg thật.

### M2 — Direct Path và Catalog

**Bằng chứng**

- Code: [`run_direct_vs_catalog_drill`](../../lab/src/template.py) (TODO 3).
- Commit: `a5d2932` — "M2: direct path vs catalog drill".
- Lệnh kiểm tra: `python lab/tools/test_lab.py lab/tests/autograder -k m2 -q` → `1 passed, 9 deselected`.
- Log: [`lab/results/pytest-core.txt`](../../lab/results/pytest-core.txt) (`test_m2_direct_path_blocks_writes_and_catalog_commits_atomically` PASSED).

| Quan sát | Kết quả chạy thật |
|---|---|
| `DirectPathTableReader(table.metadata_path).read_rows()` | `direct_read_count = 8` |
| `DirectPathTableReader.write_rows(...)` | ném `PermissionError` → `direct_write_blocked = True` |
| `catalog.load_table(...).append_rows([CHUNK-OPS-99A])` rồi `read_rows()` | `catalog_count_after_write = 9` |
| Snapshot trước / sau khi ghi qua catalog | `1001` → `1002` → `catalog_snapshot_advanced = True` |
| Con trỏ catalog sau 2 commit | `version = 3`, trỏ tới file metadata mới `v3-<uuid>.metadata.json` |

**Giải thích**

***Vì sao đọc trực tiếp theo đường dẫn metadata thì được (8 dòng) nhưng ghi trực tiếp lại bị chặn?***

**-> Trả lời:** Đọc thì chỉ xem chứ không thay đổi, ghi thì phải cập nhật "mục lục mới nhất" mà chỉ có catalog giữ. (`DirectPathTableReader.write_rows` cố tình ném `PermissionError`)

***Nếu hai writer cùng ghi một lúc mà không qua catalog thì chuyện gì xảy ra? Catalog ngăn điều đó bằng cách nào?***

**-> Trả lời:** Hai người đều làm từ 1 bản thì bản xong sau sẽ ghi đè bản xong trước (lost update). Catalog sẽ kiểm "bạn sửa từ version nào", nếu version hiện tại là mới thì từ chối (`compare_and_swap` ở file `lab/src/lakehouse_engine.py`, dòng 739), writer phải đọc lại bản mới nhất rồi thử lại.

***Vì sao sau khi ghi qua catalog thì có 9 dòng và snapshot tăng từ 1001 lên 1002?***

**-> Trả lời:** 8 dòng v1 + 1 chunk mới `CHUNK-OPS-99A` = 9. Mỗi commit thành công tạo 1 snapshot mới (với id tăng) và file metadata mới, catalog chuyển con trỏ sang file đó - bằng chứng ở row cuối trong bảng ở phần **Bằng chứng** 

***Ngoài đời thật, catalog tương ứng với dịch vụ nào?***

**-> Trả lời:** Có thể kể 1 số cái tên như AWS Glue Data Catalog, Iceberg REST Catalog, Unity Catalog/Polaris,...

**Giới hạn:** Catalog trên máy chỉ là 1 file JSON, Catalog thật như AWS Glue hay REST Catalog là 1 dịch vụ chạy trên server. Bảng cũng không phải Iceberg thật, chỉ là các file JSON/JSON mô phỏng, nên DuckDB hay Spark không mở được

### M3 — Delete-But-Still-There

**Bằng chứng**

- Code: [`run_delete_but_still_there_drill`](../../lab/src/template.py) (TODO 4).
- Commit: `d63d9b3`.
- Lệnh kiểm tra: `python lab/tools/test_lab.py lab/tests/autograder -k m3 -q` → `2 passed, 8 deselected`.
- Log: [`lab/results/pytest-core.txt`](../../lab/results/pytest-core.txt) (2 test `test_m3_*` PASSED).
- Dữ liệu thu hồi: [`lab/raw-data/logix_recalled_chunk.json`](../../lab/raw-data/logix_recalled_chunk.json) — `CHUNK-RECALL-01`, "[THU HOI PHAP LY] … YEU CAU XOA VINH VIEN".

Diễn biến snapshot: `1001` nạp 8 chunk v1 → `1002` nạp riêng `CHUNK-RECALL-01` (file riêng `data/part-<uuid>.jsonl`) → `1003` logical delete.

| Pha | Quan sát | Kết quả chạy thật |
|---|---|---|
| 1. Sau `logical_delete(["CHUNK-RECALL-01"])` | Có trong latest (`1003`)? | `present_in_latest = False` |
| | Có trong snapshot cũ (`1002`)? | `present_in_prior_snapshot = True` |
| | File chứa chunk thu hồi còn trên đĩa? | `physical_file_exists_after_delete = True` |
| 2. Sau `expire_snapshots(keep_last=1)` | Đọc snapshot `1002` | ném `KeyError` → `prior_snapshot_readable_after_expire = False`; chỉ còn snapshot `1003` |
| | File còn trên đĩa? | `physical_file_exists_after_expire_before_orphan = True` |
| 3. Sau `remove_orphan_files()` | File còn trên đĩa? | `physical_file_exists_after_orphan_cleanup = False` |
| | File bị xóa | 1 file: `data/part-<uuid>.jsonl` (đúng file chứa chunk thu hồi); latest vẫn 8 dòng |

**Giải thích**

***Vì sao sau logical delete, CHUNK-RECALL-01 biến mất ở latest nhưng vẫn đọc được ở snapshot cũ và file vẫn còn trên đĩa?***

> 💡 *Ý cần có (xóa sau khi trả lời):* Xóa logic = tạo snapshot mới "không có dòng này", không xóa file. Snapshot cũ vẫn trỏ tới file gốc → time travel vẫn đọc được. Dẫn số liệu `present_in_latest`, `present_in_prior_snapshot`, `physical_file_exists_after_delete`.

**-> Trả lời:**  

***`expire_snapshots` làm gì và vì sao sau bước này file vẫn còn?***

> 💡 *Ý cần có (xóa sau khi trả lời):* Bỏ snapshot cũ khỏi metadata (giữ `keep_last=1`) → không time travel về đó được nữa (KeyError). Nhưng chỉ sửa "mục lục", file dữ liệu chưa bị đụng tới.

**-> Trả lời:** 

***`remove_orphan_files` làm gì, vì sao phải có bước này thì file mới thật sự bị xóa?***

> 💡 *Ý cần có (xóa sau khi trả lời):* Tìm file không còn snapshot sống nào tham chiếu ("mồ côi") rồi xóa khỏi đĩa. Đây mới là xóa vật lý; dẫn `physical_file_exists_after_orphan_cleanup = False`.

**-> Trả lời:** 

***Vì sao chỉ DELETE là chưa đủ khi có yêu cầu xóa dữ liệu vĩnh viễn? Đánh đổi khi expire snapshot là gì?***

> 💡 *Ý cần có (xóa sau khi trả lời):* Chunk thu hồi chứa SĐT khách hàng (xem `logix_recalled_chunk.json`) → luật bảo vệ dữ liệu yêu cầu xóa thật; sau DELETE ai time travel vẫn đọc được. Đánh đổi: expire xong thì mất khả năng time travel/điều tra như M1. Bài để chunk ở file riêng để dễ quan sát; thực tế phải rewrite file chứa nhiều dòng.

**-> Trả lời:** 

**Giới hạn:** 

### M4 — Hash-Keyed Incremental Re-Embed

Ghi hành vi quan sát được, lệnh kiểm tra, commit và đường dẫn log. Giải thích bằng kết quả của bạn: Số lần gọi lần lượt là 8, 2 và 8; tổng 18 hàng vector, đồng thời có 64d và 128d.

**Giải thích**

***Khóa `(chunk_hash, model_id, dimension)` dùng để làm gì?***

> 💡 *Ý cần có (xóa sau khi trả lời):* Như "mã vạch" cho mỗi vector: nội dung nào (hash của text), model nào, bao nhiêu chiều. Đã có khóa → tái dùng, không gọi embedder lại → tiết kiệm chi phí.

**-> Trả lời:** 

***Vì sao lần cập nhật v2 chỉ gọi embedder 2 lần, còn chuyển sang 128d lại gọi 8 lần?***

> 💡 *Ý cần có (xóa sau khi trả lời):* v2 chỉ đổi text của 2 chunk → 2 hash mới, 6 hash cũ trùng khóa → bỏ qua. Đổi sang 128d thì `dimension` trong khóa khác → cả 8 khóa đều mới. Nếu khóa thiếu `dimension` sẽ gọi 0 lần — sai.

**-> Trả lời:** 

***Vì sao tổng là 18 hàng vector và vì sao phải giữ lại vector 64d cũ?***

> 💡 *Ý cần có (xóa sau khi trả lời):* 8 (v1, 64d) + 2 (v2 đổi, 64d) + 8 (128d) = 18. Giữ 64d để hệ thống cũ vẫn chạy trong lúc chuyển đổi (cutover), có thể so sánh/rollback; xóa ngay thì hệ thống đang dùng 64d bị hỏng.

**-> Trả lời:** 

***Embedder trong bài khác model Qwen thật ở điểm nào?***

> 💡 *Ý cần có (xóa sau khi trả lời):* Embedder bài này tạo vector từ hash (xác định, để đếm số lần gọi), không hiểu nghĩa câu; Qwen thật tạo embedding ngữ nghĩa, tốn GPU/tiền mỗi lần gọi.

**-> Trả lời:** 

**Giới hạn:** 

### M5 — Partition Pruning

Ghi hành vi quan sát được, lệnh kiểm tra, commit và đường dẫn log. Giải thích bằng kết quả của bạn: Plan có 4 file, bỏ qua ít nhất 2 file và trả đúng CHUNK-COD-01A, CHUNK-COD-01B.

**Giải thích**

***Partition summary giúp bỏ qua file như thế nào trước khi đọc dữ liệu?***

> 💡 *Ý cần có (xóa sau khi trả lời):* Mỗi file có "nhãn" tóm tắt (bucket của depot, 2 ký tự đầu của region). So nhãn với điều kiện lọc → file chắc chắn không khớp thì bỏ, không cần mở. Ít file đọc → nhanh, rẻ.

**-> Trả lời:** 

***Vì sao lọc `HN-CG` + vùng `HN` thì bỏ qua được ít nhất 2 trong 4 file?***

> 💡 *Ý cần có (xóa sau khi trả lời):* 4 file = 4 bưu cục HN-CG, HN-DD, SG-Q1, DN-HC. Theo vùng `HN`: SG, DN bị loại. Theo bucket của HN-CG: HN-DD khác bucket → loại thêm. Dẫn `total_files`, `files_pruned` từ kết quả chạy.

**-> Trả lời:** 

***Vì sao kết quả chỉ trả CHUNK-COD-01A và CHUNK-COD-01B?***

> 💡 *Ý cần có (xóa sau khi trả lời):* Chỉ 2 chunk này thuộc bưu cục HN-CG (chính sách COD). Pruning chỉ bỏ file; các dòng trong file được quét vẫn được lọc lại theo điều kiện.

**-> Trả lời:** 

***Bucket MD5 + truncate trong bài khác bucket của Iceberg production ở điểm nào?***

> 💡 *Ý cần có (xóa sau khi trả lời):* Bài dùng MD5 cho dễ quan sát; Iceberg thật dùng Murmur3 theo spec, có hidden partitioning và thống kê min/max trong manifest. Bucket có thể trùng (HN-DD và SG-Q1 cùng bucket 0) → pruning không loại hết.

**-> Trả lời:** 

**Giới hạn:** 

### Stretch S1: v2→v3 (tùy chọn, +5)

Nếu làm S1, dẫn log hai test stretch, snapshot 8/7 dòng, row ID và sidecar JSON mô phỏng deletion vector. Điểm +5 ghi riêng ngoài 100 điểm core; nếu bỏ qua, ghi rõ.

**Giải thích**

***Nâng v2 → v3 thay đổi gì (row ID)?***

> 💡 *Ý cần có (xóa sau khi trả lời):* Metadata đổi `format-version` 2 → 3, bật row lineage: mỗi dòng có `_row_id` cố định → theo dõi được từng dòng qua các phiên bản.

**-> Trả lời:** 

***Sidecar JSON trong `puffin/` mô phỏng điều gì, vì sao snapshot cũ vẫn đọc 8 dòng còn snapshot mới 7 dòng?***

> 💡 *Ý cần có (xóa sau khi trả lời):* Mô phỏng deletion vector (Iceberg v3 lưu trong file Puffin): đánh dấu dòng nào bị xóa thay vì viết lại file. Snapshot mới áp dấu xóa → 7 dòng; snapshot cũ không có dấu → 8. Đây là JSON mô phỏng, không phải Puffin thật.

**-> Trả lời:** 

**Giới hạn:** 

## 4. Quyết định kỹ thuật

Chọn một quyết định ảnh hưởng kết quả, giải thích đầu vào/đầu ra và đánh đổi. Phân biệt khái niệm production với phần engine mô phỏng.

## 5. Khó khăn và cách xử lý

Ghi lỗi thực tế, cách tái hiện, sửa đổi và kiểm tra lại.

## 6. Tự đánh giá và sử dụng AI

Đối chiếu từng CP với docs/RUBRIC.md, nêu phần chưa đạt. Ghi công cụ AI, mục đích sử dụng và việc bạn đã tự kiểm chứng.

## 7. Tài liệu tham khảo

Liệt kê nguồn và phần tham khảo, hoặc ghi không dùng nguồn ngoài.
