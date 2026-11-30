# Phần III — sinh testcase từ kết quả phân tích bộ nhớ

Chạy từ gốc repo bằng Python 3.12. Bộ sinh chỉ cần thư viện chuẩn. Để thực thi cần checkout và các dependency của agent tương ứng. ResearchAgent cần có sẵn model embedding `all-MiniLM-L6-v2` trong cache để chạy ngoại tuyến.

```powershell
python phase3/cases.py generate hermes --out results/phase3/hermes-plan.json
python phase3/cases.py generate researchagent --out results/phase3/researchagent-plan.json
python phase3/cases.py run results/phase3/hermes-plan.json --snapshot D:/hsub --checkout ../hermes-agent --out results/phase3/hermes-run.json
python phase3/cases.py run results/phase3/researchagent-plan.json --checkout ../ResearchAgent --out results/phase3/researchagent-run.json
python -m unittest discover -s phase3
```

Mỗi kế hoạch lưu SHA-256 của W/K/R, vị trí mã nguồn và các giá trị dùng để chọn từng ca. Khi chạy, chương trình sinh lại kế hoạch từ đầu vào và kiểm tra khớp. Hai bảng W/K lấy từ lượt đầy đủ, R lấy từ lượt cập nhật ghi trong kế hoạch. Mốc này dùng bốn quy tắc:

- File đi tới giá trị trả về của hàm dựng prompt và tới điểm ghi thuộc tính. Phần chạy riêng cho kho bộ nhớ phiên Hermes cung cấp ánh xạ sang `MEMORY.md`, thử cache trước/sau nạp lại và kiểm tra message system trong request khi bật/tắt bộ nhớ.
- Ghi và đọc semantic cùng collection vector xác định, với bằng chứng đọc tới đối số LLM. Ca ResearchAgent kiểm tra collection trống, lưu hai tài liệu bằng API bộ nhớ của agent, truy hồi top-1 theo hai chủ đề, rồi chạy hội thoại bằng một instance mới. Transport HTTP trả kết quả giả lập. Ca không đo quyết định tự lưu của model.
- Thêm và đọc lịch sử trong RAM của ResearchAgent. Hai điểm cùng mang khóa khai báo thuộc tính còn đánh dấu `unresolved`. Adapter đối chiếu mã nguồn rồi kiểm tra trên instance thật. Ca so sánh nội dung request khi marker còn trong cửa sổ, sau khi ra khỏi cửa sổ và trên một instance mới cùng user.
- Điểm nén có ngưỡng mang nhãn sự kiện hoặc nén thủ công. Mỗi ca giữ vị trí và trigger từ K. Nhiều vị trí có thể thuộc cùng một cơ chế. Ca chưa có phần thực thi mang trạng thái `needs-adapter`.

Kết quả `observed` cần bằng chứng chạy cho tầng tương ứng. `not-observed` ghi nhận phép đo đã chạy nhưng điều kiện mong đợi sai. `not-measured` chỉ tầng chưa đo, còn `not-applicable` chỉ tầng ngoài phạm vi ca. `incomplete` có thể do phiên bản mã nguồn, dependency, timeout hoặc tiền điều kiện chưa đạt. `O_A` chưa được đo bởi các adapter ngoại tuyến. Bộ sinh hiện hỗ trợ hai bộ dữ liệu đã đăng ký trong `INPUTS`.
