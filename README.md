# agent-memory-core v0.2: lõi tổng quát CodeQL(P) ⇒ {W, K, R, A}

Phần III dùng đầu ra CodeQL để sinh và chạy testcase theo cơ chế bộ nhớ của Hermes, ResearchAgent và OpenClaw. [Hướng dẫn chạy](phase3/README.md) · [Kế hoạch và kết quả từng agent](results/phase3/)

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

## ReadPaths và guard nén

ReadPaths.csv liệt kê lần đọc theo gốc, call site và thao tác; iota_k chọn một nhãn theo thứ tự rebuild, session-start, continuous, on-demand, other. Nhãn dựa trên gốc và lời gọi trực tiếp, không gộp ngữ cảnh từ các caller khác; đường qua wrapper sâu có thể còn mang nhãn other.

Guard của K chỉ xét tại điểm nén, tối đa hai mức caller và phần việc chính trong callee trực tiếp. Giá trị số phải thuộc phép so sánh có tên ngưỡng hoặc len; đây vẫn là heuristic, không suy ra được cấu hình runtime. Tên method nén cho phép tối đa ba đích khi resolve thất bại; method khác vẫn giữ một đích.

KStruct.ql dùng chung Compression.qll với K.ql nhưng không import Flows hoặc tính nu_j. ReadPaths có thêm nhận diện session-start theo dominance tại call site của entry. Cột via trong ReadPaths/WritePaths hiện chỉ mô tả cạnh root_call tới operation; chuỗi rỗng là lần đọc trực tiếp tại root. Không dùng cột này để suy ra toàn bộ đường gọi chỉ có cạnh CodeQL.

Chạy check-regression.ps1 với tham số Python trỏ tới interpreter để tạo database fixture, chạy truy vấn và kiểm tra CSV. check_regression.py ghi mọi khác biệt giữa hợp nhãn ReadPaths và R vào results/read-context-differences.csv. Nhãn other theo từng đường có thể cùng tồn tại với nhãn khác, trong khi R chỉ trả other nếu không có nhãn nào.

## Conservative structural reports

K/KStruct preserve explicit trigger, reason and event string arguments as trigger:<value>; force=True takes priority as manual. Numeric and timing guards are exported separately as guard_evidence. Missing inferred thresholds are unknown, not infinity. Trigger metadata is a caller claim, not proof that the event occurred.

ReadPaths and WritePaths now exclude edges supported only by method-name coincidence, including intermediate edges. This can miss dynamic dispatch. The via column still describes only the first edge; it is not a whole-path CodeQL-only score. WritePaths exports selector and in_loop for its reported root call, not every branch in downstream functions.

SnapshotReads reports structural candidates with origin_backend, store, origin_at and field. These are not automatically included in R or A: co-location of a store read and a field assignment does not prove data dependence. R uses a dedicated read-to-LLM taint configuration. The dict.fromkeys model is restricted to the builtin API, not arbitrary user methods of that name.
Taint fallback now also requires type/receiver evidence; name-only edges remain structural candidates for K but do not transmit taint. List/tuple starred unpack propagates content taint into the resulting container. This loses precision at container-element granularity and remains an over-approximation.

SnapshotFlow is opt-in diagnostics. Supply a headerless CSV of source locations using --external=selectedSource=<file.csv>. It reports reachable expression/return nodes and does not force an LLM classification. Runtime-generated forwarding methods using importlib/getattr are not automatically connected by matching string literals; unresolved dispatch can leave to_llm=0 even when prompt construction is reachable. A zero means not established by this analysis, not proof of absence.
## JavaScript and TypeScript

Bộ query riêng ở core-js/ hỗ trợ Node filesystem, SQLite prepared statements và một số SDK LLM. Xem core-js/README.md để biết phạm vi, giới hạn và cách chạy run-js.ps1. Kết quả JS dùng aggregate-js.py; không đưa CSV có unknown vào aggregate.py của Python. Lambda chưa đủ dữ kiện được giữ null.
