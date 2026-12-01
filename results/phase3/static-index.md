# Phụ lục 2 · Kiểm kê từng dòng phần II

Giải nén static-rows.csv.gz rồi lọc theo agent, bảng, vị trí hoặc ID. Số dòng bắt đầu từ 1 sau tiêu đề của file nguồn. Một dòng có thể cấp bằng chứng cho nhiều ca. Cột dùng trực tiếp chỉ đếm dòng xuất hiện trong evidence hoặc support của plan. Một API được gọi trong lúc chạy có thể chưa được dùng làm điều kiện sinh.

| Agent | Bảng | Dòng | Dùng trực tiếp | Còn lại | Tệp nguồn |
|---|---|---:|---:|---:|---|
| hermes | W | 608 | 1 | 607 | results/hermes_v4/W.csv |
| hermes | K | 230 | 13 | 217 | results/hermes_v4/K.csv |
| hermes | R | 1186 | 5 | 1181 | results/session-prompt/field-hermes/R.csv |
| hermes | WritePaths | 103629 | 6 | 103623 | results/hermes_v4/WritePaths.csv |
| hermes | Omega | 970 | 0 | 970 | results/hermes_v4/Omega.csv |
| hermes | ReadPaths | 344622 | 0 | 344622 | results/hermes_v4/ReadPaths.csv |
| hermes | StoreFlow | 324 | 0 | 324 | results/hermes_v4/StoreFlow.csv |
| hermes | Structure | 5007 | 0 | 5007 | results/hermes_v4/Structure.csv |
| hermes | SnapshotReads | 21 | 0 | 21 | results/hermes_v4/SnapshotReads.csv |
| hermes | KStruct | 230 | 0 | 230 | results/hermes_v4/KStruct.csv |
| researchagent | W | 3 | 3 | 0 | results/researchagent_v2/W.csv |
| researchagent | K | 0 | 0 | 0 | results/researchagent_v2/K.csv |
| researchagent | R | 7 | 3 | 4 | results/session-prompt/field-researchagent/R.csv |
| researchagent | Omega | 4 | 3 | 1 | results/researchagent_v2/Omega.csv |
| researchagent | ReadPaths | 9 | 0 | 9 | results/researchagent_v2/ReadPaths.csv |
| researchagent | WritePaths | 2 | 0 | 2 | results/researchagent_v2/WritePaths.csv |
| researchagent | StoreFlow | 6 | 0 | 6 | results/researchagent_v2/StoreFlow.csv |
| researchagent | Structure | 24 | 0 | 24 | results/researchagent_v2/Structure.csv |
| researchagent | SnapshotReads | 0 | 0 | 0 | results/researchagent_v2/SnapshotReads.csv |
| researchagent | KStruct | 0 | 0 | 0 | results/researchagent_v2/KStruct.csv |
| openclaw | W | 1023 | 5 | 1018 | results/openclaw_js_v3/W.csv |
| openclaw | K | 0 | 0 | 0 | results/openclaw_js_v3/K.csv |
| openclaw | R | 1376 | 0 | 1376 | results/openclaw_js_v3/R.csv |
| openclaw | FileWriteOperands | 570 | 3 | 567 | results/openclaw-write-operands/FileWriteOperands.csv |
| openclaw | PreparedTableSites | 450 | 5 | 445 | results/openclaw-prepared-final/PreparedTableSites.csv |
| openclaw | Omega | 694 | 0 | 694 | results/openclaw_js_v3/Omega.csv |
| openclaw | ReadPaths | 89466 | 0 | 89466 | results/openclaw_js_v3/ReadPaths.csv |
| openclaw | WritePaths | 7573 | 0 | 7573 | results/openclaw_js_v3/WritePaths.csv |
| openclaw | StoreFlow | 145 | 0 | 145 | results/openclaw_js_v3/StoreFlow.csv |
| openclaw | Structure | 2916 | 0 | 2916 | results/openclaw_js_v3/Structure.csv |

## Ý nghĩa mã lý do

- **PreparedTableSites** — Câu prepare có bảng hoặc biến ở mệnh đề SQL. Chưa ghép được một cặp có adapter kiểm tra bằng cùng ID.
- **W** — Điểm ghi độc lập. Chưa ghép được kho, thao tác và điểm vào mà fixture hỗ trợ.
- **R** — Chưa đủ bằng chứng về đường đọc tới SDK hoặc chưa có adapter cho nguồn đọc này.
- **K** — Điểm gọi có thể nén. Trigger hiện tại chưa đủ để chọn nhánh và xây dựng đối chứng.
- **Omega** — Điểm xoá chưa được dùng làm đầu vào trực tiếp cho ca có cùng kho và vòng đời.
- **ReadPaths** — Đường gọi phụ trợ. Bộ sinh dùng bằng chứng ở R và đối chiếu runtime.
- **WritePaths** — Đường gọi chưa ghép đúng sink, kho và điểm vào được hỗ trợ.
- **StoreFlow** — Cạnh giữa kho chưa có fixture chứng minh cùng bản ghi qua cả hai kho.
- **FileWriteOperands** — Biến đường dẫn của một lệnh ghi ngoài các nhánh dreaming đã ghép.
- **SnapshotReads** — Bằng chứng snapshot phụ trợ. Bộ sinh dùng R và phép đo tại SDK.
- **Structure** — Dữ kiện cấu trúc dùng để diễn giải kiến trúc.
- **KStruct** — Góc nhìn cấu trúc của K. Bộ sinh dùng K có thêm thông tin luồng.
- **WStruct** — Góc nhìn cấu trúc của W. Bộ sinh dùng W.

A là bản tổng hợp JSON chứa cả bản sao W/K/R. Kiểm toán tính riêng điều kiện observed_delete_matches và các trường kiến trúc trong báo cáo. Bảng đường gọi lấy từ lượt phân tích đầy đủ. R của Python lấy từ lượt cập nhật, nên số đường cũ không dùng làm mẫu số cho R mới.
