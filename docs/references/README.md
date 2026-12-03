# Phạm vi mô phỏng và tài liệu tham khảo

## Engine của bài

LocalIcebergCatalog/LocalIcebergTable là mô phỏng, lưu metadata/manifest bằng JSON, data bằng JSONL. Sidecar trong puffin/ là JSON mô phỏng deletion vector, không phải Puffin binary. Bucket dùng MD5 ổn định thay vì Murmur3; embedder tạo vector bằng token hash, không tải Qwen và không đánh giá chất lượng truy hồi.
Catalog dùng khóa writer theo hệ điều hành và thay con trỏ bằng os.replace trên filesystem cục bộ. Lần commit bị từ chối không được ghi đè metadata hoặc manifest list đã công bố. Không coi đây là kiểm chứng hệ thống REST Catalog phân tán.

## Tham khảo ngoài core

[SQL DuckDB](duckdb/iceberg_duckdb_reference.sql) dành cho một môi trường Iceberg thật được cấu hình riêng; không trỏ vào warehouse JSON của engine. SQL tham khảo chưa được nghiệm thu bằng một lượt DuckDB thật trong đợt chỉnh sửa này.

Nguồn: [Iceberg specification](https://iceberg.apache.org/spec/), [Puffin specification](https://iceberg.apache.org/puffin-spec/).
