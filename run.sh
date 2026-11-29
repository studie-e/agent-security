#!/usr/bin/env bash
# Dùng: ./run.sh <thư mục source agent> [out_dir]
# Biến môi trường: CODEQL (đường dẫn CLI), RAM (MB, mặc định 4096), THREADS (mặc định 0 = tất cả nhân)
set -euo pipefail
SRC=$1; OUT=${2:-out}; HERE=$(cd "$(dirname "$0")" && pwd)
CODEQL=${CODEQL:-codeql}; RAM=${RAM:-4096}; THREADS=${THREADS:-0}
mkdir -p "$OUT"
$CODEQL database create "$OUT/db" --language=python --source-root="$SRC" --overwrite --threads="$THREADS" --ram="$RAM" >/dev/null
# chạy chung một lần để các query dùng lại kết quả taint của nhau
queries=()
for q in W R K Omega StoreFlow WritePaths ReadPaths SnapshotReads Structure; do queries+=("$HERE/core/$q.ql"); done
"$CODEQL" database run-queries "$OUT/db" "${queries[@]}" --ram="$RAM" --threads="$THREADS" >/dev/null
for q in W R K Omega StoreFlow WritePaths ReadPaths SnapshotReads; do
  $CODEQL bqrs decode --format=csv "$(find "$OUT/db/results" -name "$q.bqrs")" > "$OUT/$q.csv"
done
python3 "$HERE/aggregate.py" "$OUT"
