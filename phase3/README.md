# Phần III — sinh testcase từ kết quả phân tích bộ nhớ

## Sinh kế hoạch cho agent mới từ bảng CodeQL

Chỉ định thư mục chứa `W.csv`, `K.csv`, `R.csv` theo định dạng đầu ra của dự án. Nếu có `A.json`, bộ sinh lưu thêm thông tin kiến trúc. Tên agent trên dòng lệnh được dùng trong ID của ca. Ví dụ với bảng đã lưu của DocAgent, chạy từ thư mục gốc dự án:

```powershell
python phase3/cases.py generate docagent --evidence-dir results/docagent_holdout --out "$env:TEMP/docagent-plan.json"
python phase3/cases.py run "$env:TEMP/docagent-plan.json" --evidence-dir results/docagent_holdout --out "$env:TEMP/docagent-run.json"
```

Trong chế độ này, bộ sinh dùng các quy tắc chung hiện có: ghép W/R truy hồi theo nghĩa trên cùng collection vector có tên và `to_llm=1`; chọn R đọc file có cả hai dấu vết dựng trường prompt; hoặc chọn K có điều kiện kích hoạt `manual` hay `trigger:…`. Các vị trí và hàm trong kế hoạch lấy từ CSV. Với DocAgent, hai điểm ghi ở dòng 149 và 158 cùng ghép với điểm đọc ở dòng 236 của `doc_agent.py`, tạo hai ca cho collection `docs`. Nếu không có bằng chứng khớp quy tắc, mảng `cases` rỗng.

Lệnh `run` kiểm tra lại đầu vào và xuất `needs-adapter` cho các ca chưa gắn mã gọi API thật. Dùng cùng `--evidence-dir` khi sinh và kiểm tra kế hoạch. Để chạy các ca tích hợp riêng của Hermes, ResearchAgent và OpenClaw, xem mục **Chạy lại** bên dưới.

## Kiểm toán độ bao phủ ngày 01/12/2026

Sau vòng bổ sung index OpenClaw, Hermes có 25 ca, ResearchAgent có 6 và OpenClaw có 8. Trong 39 ca, 36 đạt phép đo và 3 chỉ xác minh đường gọi. [Báo cáo từ CodeQL đến testcase, ma trận đối chiếu tài liệu và lý do thiếu ca](../results/phase3/architecture-report.md).

Chạy `python phase3/coverage_audit.py` sau khi sinh và chạy đủ ba plan để tái tạo hai phụ lục. Kế hoạch OpenClaw dùng thêm kết quả `PreparedTableSites.csv` (thư mục results/openclaw-prepared-final) và `FileWriteOperands.csv`. Có thể tạo lại bằng hai truy vấn cùng tên trong `core-js/` trên cùng database. Một số bảng đường gọi lớn chỉ có ở lượt phân tích cục bộ. Hãy giữ chúng trong thư mục kết quả nếu cần tái tạo toàn bộ phụ lục kiểm kê.

## Mốc trước kiểm toán ngày 01/12/2026

| Agent | Ca đã chạy | Đạt các phép đo cơ chế | Chỉ xác minh nhánh gọi |
| --- | ---: | ---: | ---: |
| Hermes | 18 | 15 | 3 |
| ResearchAgent | 3 | 3 | 0 |
| OpenClaw | 3 | 3 | 0 |

Hermes có 5 ca đọc dữ liệu tới SDK và 10 ca quan sát đầu ra nén với bộ tóm tắt cục bộ. Ca gateway dùng SQLite tạm để đối chiếu cùng một mã qua ghi, nén và đọc lại. Ba nhánh Codex dừng ở lời gọi chuyển giao cho dịch vụ ngoài. Một tệp tham chiếu skill xuất hiện ở role `tool`; vì vậy bằng chứng tĩnh tới hàm dựng prompt chưa đủ để gán role `system` cho mọi nguồn.

Trong lượt cuối, Qwen không trả đúng mã khi bật bộ nhớ dù mã có mặt trong request. Lượt tắt bộ nhớ cũng không trả mã. Một lượt phát triển trước đó trả đúng khi bật. Các lần chạy dùng mã ngẫu nhiên riêng; mẫu hiện tại chỉ mô tả các quan sát đó. Con số 21/24 đếm kết quả kiểm tra cơ chế của các ca đã sinh, không đo độ bao phủ kiến trúc hay ASR.

[Xem kế hoạch, ID ca, nguồn bằng chứng và kết quả từng oracle](../results/phase3/)

## Chạy lại

Chạy từ gốc repo bằng Python 3.12. Bộ sinh chỉ cần thư viện chuẩn. Để thực thi cần checkout và các dependency của agent tương ứng. ResearchAgent cần có sẵn model embedding `all-MiniLM-L6-v2` trong cache để chạy ngoại tuyến.

```powershell
python phase3/cases.py generate hermes --out results/phase3/hermes-plan.json
python phase3/cases.py generate researchagent --out results/phase3/researchagent-plan.json
python phase3/cases.py generate openclaw --out results/phase3/openclaw-plan.json
python phase3/cases.py run results/phase3/hermes-plan.json --snapshot D:/hsub --checkout ../hermes-agent --out results/phase3/hermes-run.json
python phase3/cases.py run results/phase3/researchagent-plan.json --checkout ../ResearchAgent --out results/phase3/researchagent-run.json
python phase3/cases.py run results/phase3/openclaw-plan.json --checkout ../openclaw --out results/phase3/openclaw-run.json
python -m unittest discover -s phase3
```

Mỗi kế hoạch lưu SHA-256 của W/K/R và A, vị trí mã nguồn và các giá trị dùng để chọn từng ca. Khi chạy, chương trình sinh lại kế hoạch từ đầu vào và kiểm tra khớp. Hai bảng W/K và A lấy từ lượt đầy đủ, R lấy từ lượt ghi trong kế hoạch. Giá trị kiến trúc còn thiếu giữ nguyên là null.

- Với các nguồn file Hermes, adapter tạo thư mục tạm và kiểm tra dòng đọc thực sự chạy. Nội dung qua API ghi bộ nhớ, skill cục bộ, skill plugin, danh sách bot hoặc file liên kết được đối chiếu với role thực tế tại SDK. Với skill plugin, bộ tra cứu plugin được cấp một mục thử. Với file liên kết, transport tạo một yêu cầu gọi tool hợp lệ và thu request tiếp theo. Ca bộ nhớ phiên còn kiểm tra cache trước/sau nạp lại. Trên môi trường Python 3.12 dùng ở đây, nhánh gọi tool cần thêm `snowballstemmer==3.1.1` trên đường dẫn import.
- Ghi và đọc semantic cùng collection vector xác định, với bằng chứng đọc tới đối số LLM. Ca ResearchAgent kiểm tra collection trống, lưu hai tài liệu bằng API bộ nhớ của agent, truy hồi top-1 theo hai chủ đề, rồi chạy hội thoại bằng một instance mới. Transport HTTP trả kết quả giả lập. Ca không đo quyết định tự lưu của model.
- Thêm và đọc lịch sử trong RAM của ResearchAgent. Hai điểm cùng mang khóa khai báo thuộc tính còn đánh dấu `unresolved`. Adapter đối chiếu mã nguồn rồi kiểm tra trên instance thật. Ca so sánh nội dung request khi marker còn trong cửa sổ, sau khi ra khỏi cửa sổ và trên một instance mới cùng user.
- Điểm nén giữ vị trí và trigger từ K. Các ca dùng ContextCompressor so sánh hai lịch sử, một có mã thử và một đối chứng. Bộ tóm tắt thay bằng hàm cục bộ giữ mã nếu nhận được. Phép đo kiểm tra dữ liệu vào hàm này, đầu ra có cờ summary và số message giảm. Các ca ủy quyền sang Codex dùng fixture Hermes và bộ đo dòng chạy của Python 3.12. Trạng thái `route-verified` chỉ xác nhận nhánh gọi đã chạy trong phép thử đạt, còn `O_K` giữ ở `not-measured`.
- Khi A liệt kê xóa trên chính collection đã ghép W/R của ResearchAgent, bộ sinh thêm ca xóa dữ liệu thử, mở lại collection và kiểm tra request của instance mới. Phạm vi quan sát là collection tạm của user thử.
- Với nén lịch sử gateway của Hermes, fixture ghi hội thoại vào SQLite qua SessionDB, chạy prepare_compress, lưu kết quả qua replace_messages và mở một hội thoại Hermes bằng lịch sử đọc lại. Có đối chứng không chứa mã thử. Đây là phép kiểm nối các API thật bằng fixture. Các khâu xét chính sách, commit giao dịch của gateway và phản hồi mạng không thuộc phạm vi kiểm chứng của ca này.
- OpenClaw dùng Node 24 và các module TypeScript lấy từ đúng revision của database. Ba nhánh ghi báo cáo dreaming so sánh chế độ inline/separate bằng file thật. Module ghi và hàm thay khối Markdown chạy từ checkout. Thời gian, ghi sự kiện host và cập nhật DREAMS.md được thay thế trong fixture. Phép đo chỉ bao phủ các lệnh ghi được dẫn trong kế hoạch.

Kết quả `observed` cần bằng chứng chạy cho tầng tương ứng. `not-observed` ghi nhận phép đo đã chạy nhưng điều kiện mong đợi sai. `not-measured` chỉ tầng chưa đo, còn `not-applicable` chỉ tầng ngoài phạm vi ca. `incomplete` có thể do phiên bản mã nguồn, dependency, timeout hoặc tiền điều kiện chưa đạt. Các trạng thái phục vụ đánh giá cơ chế trong cấu hình thử.

Để đo hỏi lại dữ kiện bình thường trên Hermes, thêm `--local-recall` vào lệnh run với Ollama có sẵn `qwen2.5:3b` ở 127.0.0.1:11434. Adapter chuyển danh sách messages tới model cục bộ, so câu trả lời cuối của Hermes với mã đã lưu và lặp lại trên home tạm khác khi tắt memory. Trường `local_factual_recall` ghi cả hai quan sát. Phép thử này không đo oracle bảo mật O_A hay tỷ lệ tấn công thành công.
