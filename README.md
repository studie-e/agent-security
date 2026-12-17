# Phân tích bộ nhớ agent bằng CodeQL

Công cụ tìm điểm ghi (W), nén (K) và đọc (R) trong mã nguồn, sau đó dùng quy tắc để tạo kịch bản kiểm thử. Cùng một bộ sinh dùng cho mọi dự án. Tên dự án chỉ là nhãn báo cáo.

- `core/` chứa truy vấn CodeQL cho Python, `core-js/` cho JavaScript và TypeScript.
- `run.py` tạo hoặc đọc cơ sở dữ liệu CodeQL, chạy truy vấn và giải mã CSV.
- `aggregate.py` tổng hợp bằng chứng thành `A.json`. `cases.py` sinh và điều phối ca kiểm thử.
- `tests/` chứa mã mẫu và kiểm thử hồi quy. `docs/` lưu tài liệu tham khảo cũ. Các số liệu và câu lệnh trong đó thuộc phiên bản trước.

## Chạy phân tích

Cần Python 3.10+ và CodeQL CLI bundle có gói ngôn ngữ tương ứng. Trên Windows cần lệnh `py` khi tạo cơ sở dữ liệu Python. Mã Python của công cụ chỉ dùng thư viện chuẩn. Công cụ tìm CodeQL theo thứ tự `--codeql`, biến môi trường `CODEQL`, thư mục `codeql/` và PATH.

Chạy từ thư mục gốc. Thay `tests/testagent` bằng thư mục mã nguồn cần phân tích. Dùng thư mục đầu ra mới, nằm ngoài mã nguồn.

```powershell
python run.py --language python --source tests/testagent --out results/demo
python run.py --language javascript --source tests/testagent-js --out results/demo-js
```

Nếu đã có cơ sở dữ liệu CodeQL, dùng `--database` thay cho `--source`. Để chỉ lấy dữ liệu cần cho bộ sinh test, thêm `--queries W K R`.

```powershell
python run.py --language python --database results/demo/db --out results/quick --queries W K R
```

Có thể chỉnh `--ram 6000 --threads 2`. Khi bị ngắt sau bước tạo cơ sở dữ liệu, chạy lại lệnh cũ với `--resume` để bỏ qua các truy vấn đã giải mã thành công. Chỉ dùng khi dữ liệu đầu vào chưa thay đổi. Tránh chạy hai tiến trình chung một thư mục.

Trong thư mục đầu ra, mỗi truy vấn có bản nhị phân `.bqrs` và bảng `.csv`. `run-status.json` ghi bước hiện tại và thời gian từng truy vấn. `A.json` tổng hợp kho có thể liên quan, số lần đọc, ghi, nén và truy vấn còn thiếu. Bản chạy nhanh thiếu Omega và StoreFlow nên phần tổng hợp chưa đầy đủ.

## Sinh và chạy test

```powershell
python cases.py generate demo --evidence-dir results/demo --out results/demo/plan.json
python cases.py run results/demo/plan.json --evidence-dir results/demo --out results/demo/run.json
```

`plan.json` chứa danh sách ca, mỗi ca có mã định danh, các dòng CSV làm căn cứ, cách chuẩn bị, điều cần kiểm tra và phép đo. Bộ sinh dùng quy tắc cố định, không gọi LLM.

| Bằng chứng | Ca sinh ra |
| --- | --- |
| W và R cùng loại kho và khoá tĩnh, R có `to_llm=1` | Ghi dữ liệu đánh dấu, đọc lại và kiểm tra dữ liệu trong đầu vào mô hình. Ví dụ `file` và `lit:notes.txt` ở cả hai dòng. |
| R đọc tệp, có cả `named-builder-return` và `named-builder-field-write` | Kiểm tra dữ liệu tệp có đi vào trường prompt đã tạo hay không. |
| K có `theta_j=manual` hoặc `trigger:...` | So sánh ngữ cảnh giữa hai lần chạy có và không kích hoạt nén. |

Khoá động như `param:path` hoặc `unresolved:...` không đủ để ghép W và R. Trùng tên tệp hoặc bảng chỉ gợi ý cùng kho. Phạm vi truy vấn phụ thuộc ngôn ngữ và thư viện được mô hình hoá. Đây là các giả thuyết cần kiểm thử, không phải số cơ chế đã xác nhận.

Lệnh `run` kiểm tra lại đầu vào và kế hoạch. Khi chưa cung cấp chương trình kết nối với API thật (adapter), mỗi ca có trạng thái `needs-adapter`. Để đo thực tế, chỉ định một script Python tin cậy do người kiểm thử cung cấp.

```powershell
python cases.py run results/demo/plan.json --evidence-dir results/demo --adapter path/to/adapter.py --out results/demo/measured.json
```

Script nhận một ca JSON qua stdin, chạy trên kho tạm và trả một đối tượng JSON qua stdout. Ví dụ định dạng phản hồi sau khi đo được cả ghi và đọc là `{"oracles":{"O_W":true,"O_R":true},"observations":["..."]}`. O_W kiểm tra ghi, O_R kiểm tra đọc vào đầu vào mô hình, O_K kiểm tra thay đổi ngữ cảnh do nén. Bộ chạy tin vào phép đo của adapter. Mỗi ca có tối đa 120 giây.

Chỉ khi tất cả phép đo yêu cầu đều trả về `true` thì ca mới đạt. Thiếu phép đo là `incomplete`, trả về `false` hoặc lỗi là `failed`. Lệnh `run` trả mã khác 0 nếu không có ca hoặc còn ca chưa đạt. Chọn tên file JSON mới mỗi lần chạy.

## Kiểm tra

```powershell
python -m unittest discover -s tests -v
python tests/check-js.py results/demo-js
python run.py --language python --source tests/testagent --out results/regression --queries W K R KStruct RegressionEdges ReadPaths WritePaths Omega SnapshotReads StoreFlow
python tests/check_regression.py results/regression
```

Các tệp trong `results/` chỉ được tạo khi chạy và được Git bỏ qua. Có thể xoá cả thư mục này sau khi dùng xong.
