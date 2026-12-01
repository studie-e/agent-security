# Danh sách công việc đánh giá phần II–III

- [x] Chốt nguồn, phiên bản và mẫu số kiến trúc cho từng agent.
- [x] Ánh xạ từng testcase sang dòng W/K/R/A, quy tắc sinh, thao tác thử và oracle.
- [x] Duyệt ngược từng mục kiến trúc và kiểm kê toàn bộ dòng Phase II bị bỏ qua.
- [x] Phân biệt điểm mù CodeQL, nhánh bộ sinh còn thiếu, sự khác phiên bản và giới hạn đo.
- [x] Sửa các khoảng trống có bằng chứng, bổ sung hồi quy, sinh và chạy lại các ca chịu ảnh hưởng.
- [x] So sánh trước/sau, kiểm tra tính khớp ID, hash và mẫu số.
- [x] Hoàn thiện báo cáo, kiểm tra tài liệu và công bố kết quả đã xác minh.

## Vòng OpenClaw về chỉ mục SQLite

- [x] Đối chiếu đủ 49 cặp cơ chế–đường dẫn bằng Git blob của hai revision.
- [x] Chạy truy vấn builder trên writer đúng commit DOCX và truy vấn prepare trên database OpenClaw hiện có.
- [x] Kiểm ba cơ chế ghi index và truy hồi trên cùng ID sau khi mở lại SQLite.
- [x] Chạy đủ tám ca OpenClaw, hồi quy bộ sinh và tái tạo phụ lục.
- [x] Ghi nguyên nhân, giới hạn và sáu bước tiếp theo kèm tiêu chí nghiệm thu trong [mục 8 của báo cáo](architecture-report.md).
