# agent-memory-core v0.2: lõi tổng quát CodeQL(P) ⇒ {W, K, R, A}

    CODEQL=/path/to/codeql RAM=5000 ./run.sh <thư_mục_source_agent> out
    # -> out/W.csv, R.csv, K.csv, Omega.csv, StoreFlow.csv, WritePaths.csv, A.json

Yêu cầu: CodeQL CLI >= 2.27, Python 3. Agent Python. Với repo cỡ Hermes (~800k dòng)
cần >= 8 GB RAM; trên máy 2 nhân / 7 GB, riêng phần cấu trúc (core/Structure.ql) chạy trong khoảng 2–3 phút.

## Nguyên tắc: không dùng tên riêng của agent nào

| Thành phần | Cách nhận diện tổng quát |
|---|---|
| Ghi / đọc kho | Primitive I/O: `open().write`, `FileSystemWriteAccess` của CodeQL, `Path.read_text`, `SqlExecution`, ghi qua handle trong callback (mẫu ghi nguyên tử), vector DB, biến toàn cục |
| Vị trí l_i / l_k | **Nâng** từ primitive lên caller chừng nào đường dẫn đích còn là tham số: l_i là nơi đích ghi được quyết định |
| Định danh kho | Khoá suy từ nguồn gốc đường dẫn: `lit:<path>`, `call:<hàm tạo path>`, `attr:<thuộc tính>`, `table:<bảng>`, `coll:<collection>`; W và R cùng khoá thì là cùng kho |
| Kho bộ nhớ | Định nghĩa ngữ nghĩa: kho được ghi **và** được đọc lại vào input LLM (`to_llm = 1`) |
| Lời gọi LLM | Hình dạng API: `*.completions.create`, `*.responses.create`, `*.messages.create`, `*.generate_content`, litellm, ollama; đầu vào gồm cả `*args`, `**kwargs` |
| Tool | Decorator `@tool`…; lời gọi đăng ký có `handler/func=` kèm `name/schema=`; registry dạng dict |
| Call graph | CodeQL + bổ sung: annotation kiểu tham số, phép gán `X.a = C(...)`, `self.m()` trong lớp, tên method duy nhất (`maxNameTargets()`) |
| Trạng thái đối tượng | `self.X = v` ở method này chảy tới `self.X` ở method khác cùng lớp |
| Điểm nén K | Callee có tên mang nghĩa nén **và** thực sự dẫn tới lời gọi LLM; cột `nested` đánh dấu call nằm bên trong hệ thống nén |
| θ | Giá trị tĩnh nếu có; `dynamic` (so với `*threshold*`, `should_compress()`…); `time`; `event` (trong except); `manual` (`force=True`) |
| Ω | Xoá vật lý (remove/unlink, DELETE, vector delete) và xoá logic (hàm động từ remove/delete/forget… ghi lại kho trong ≤ 3 bước); chỉ tính khi reachable từ entry/tool/hàm được đăng ký |

Mọi từ vựng và mô hình thư viện nằm ở mục 0 của `core/AgentCore.qll`.
Khi một agent cần mô hình riêng, đặt nó trong file riêng; không sửa lõi.

## Hiệu năng: các lựa chọn để chạy được trên repo lớn
- Không dùng bao đóng `calls+` trên toàn call graph; mọi quan hệ khả đạt đều có điểm xuất phát
  (từ tool, từ loop, từ init, hoặc tổ tiên của các hàm chứa W/R/K).
- Bước taint bổ sung hẹp (danh sách method/thuộc tính cụ thể), không lan qua mọi `obj.attr`.
- Sink cho guard chỉ gồm guard có chi phối một lệnh ghi bộ nhớ.

## Kiểm chứng
`testagent/` gồm `agent.py` và `store.py` (kho file dùng ghi nguyên tử, staticmethod, registry lambda,
annotation, snapshot qua `self.X`); giá trị kỳ vọng ghi trong comment.
