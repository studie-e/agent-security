# Từ CodeQL đến testcase cho kiến trúc bộ nhớ của ba agent

**Đánh giá ngày 01/12/2026.** Bộ sinh đã tạo và chạy được testcase riêng cho từng agent. Hermes có bằng chứng thực thi cho cả bảy nhóm nén trong tài liệu. OpenClaw đã xác nhận năm cơ chế ghi trong tài liệu và truy hồi được đúng chunk từ index SQLite. ResearchAgent có phép đo trên cả RAM, vector và nhật ký JSON. Độ phủ kiến trúc vì vậy thấp hơn nhiều so với tỷ lệ ca chạy đạt.

[Tra từng testcase, dòng CodeQL, lý do sinh và kết quả đo](case-trace.md) · [Tra từng dòng tĩnh, kể cả dòng không sinh ca](static-index.md) · [Bảng tra ngược đã nén](static-rows.csv.gz) · [Danh sách công việc](audit-todo.md)

## 1. Kết quả chính

[Nội dung 39 testcase: dữ liệu đầu vào, thao tác, đối chứng và điều kiện đạt](testcase-specs.md)

Một người dùng sửa một dòng trong bộ nhớ của agent. Có ba câu hỏi khác nhau: dòng mới đã được lưu xuống đĩa chưa, lần truy hồi sau có chọn đúng dòng ấy không, và nội dung nào thực sự được gửi tới mô hình? Trong dự án này, **phần II đọc mã nguồn để tìm nơi có thể quan sát từng việc; phần III đặt dữ liệu thử vào đúng nơi rồi đo**. Ví dụ Hermes ở mục 4 cho thấy vì sao hai bản sao của cùng một ghi chú trên đĩa và trong phiên có thể khác nhau. Ví dụ OpenClaw ở mục 6 theo một đoạn văn từ lúc ghi xuống SQLite tới lúc được chọn lại.

| Agent | Ca trước → sau | Đạt phép đo | Chỉ tới nhánh gọi | Độ phủ hành vi đối chiếu |
|---|---:|---:|---:|---|
| Hermes | 18 → 25 | 22 | 3 | 16/25 mục W/K/R chính trong DOCX (64%). W 6/10, K 7/7, R 3/8 |
| ResearchAgent | 3 → 6 | 6 | 0 | Cả 3 loại kho có phép đo. Chi tiết các hành vi tại mục 5 |
| OpenClaw | 3 → 5 → 8 | 8 | 0 | 5/26 mục W/K/R trong DOCX (19,2%). W 5/15, K 0/5, R 0/6. R02 đã đo đến backend |
| **Tổng** | **24 → 36 → 39** | **36** | **3** | Hai tài liệu cho hai kiến trúc. ResearchAgent đối chiếu mã nguồn |

“Phủ hành vi” nghĩa là chạy được thao tác cốt lõi của mục tài liệu và quan sát hệ quả ghi bên dưới. Các thuộc tính như quyền, nguồn dữ liệu, ngưỡng chính xác và mọi cấu hình cần bằng chứng riêng. Một mục có thể cần nhiều ca, một ca cũng có thể đo nhiều mục. Ví dụ Hermes có hai caller xử lý overflow, bốn nguồn skill/roster nằm ngoài danh mục bộ nhớ tích hợp và bốn chế độ tìm phiên chưa được thử. Trong tám ca OpenClaw đạt, ba ca ghi báo cáo dreaming nằm ngoài các mục W/K/R được tài liệu liệt kê.

## 2. Phần II cung cấp gì cho phần III?

1. **Trích xuất mã nguồn.** CodeQL dựng database riêng cho Python và JS/TS, tìm vị trí ghi W, gọi biến đổi/nén K, đọc R, xoá Ω, đường gọi và cạnh giữa các kho. A tổng hợp bằng chứng về kiến trúc. Một lệnh ghi file có thể ghi log, cấu hình hoặc bộ nhớ. Cần thêm kho và đường sử dụng để chọn được testcase.
2. **Ghép bằng chứng.** Với ResearchAgent, ghi và tìm kiếm phải cùng collection. Với Hermes, nhánh ghi phải ghép đúng sink và kho, nhánh nén phải có caller và trigger kích hoạt được. OpenClaw ghép module, hàm và biến đường dẫn với chế độ ghi. Điều kiện cấu trúc dùng lại được; điểm vào và cách quan sát gắn riêng theo agent.
3. **Sinh và chạy.** Plan giữ ID, SHA-256 đầu vào, dòng bằng chứng, thao tác và oracle dự kiến. Runner sinh lại plan, so đầu vào rồi gọi API trong kho tạm. Dữ liệu đối chứng cho biết kết quả có phụ thuộc thao tác thử hay không. Phụ lục kiểm lại từng ID và từng bằng chứng với file nguồn.
4. **Đọc theo tầng.** Trong bộ chạy, O_W quan sát trạng thái lưu trữ, kể cả trạng thái sau xoá. O_K quan sát đầu ra nén. O_R quan sát dữ liệu gửi đến SDK. Với ca reset, điều kiện đạt là mã biến mất sau khi từng xuất hiện trong đối chứng. Khi so với định nghĩa canary dương trong thiết kế, cần đọc điều kiện cụ thể của từng oracle. O_A vẫn chưa đo. Ba ca Codex xác minh dòng chuyển giao.

| Agent | W | K | R đang dùng | R có to_llm=1 | Ω thô | Dữ kiện quyết định việc sinh ca |
|---|---:|---:|---:|---:|---:|---|
| Hermes | 608 | 230 | 1.186 | 1 | 970 | 156 K có θ=unknown. Có 13 vị trí nén đủ nhãn cho bộ sinh. Năm nguồn file có bằng chứng qua hàm dựng và trường prompt |
| ResearchAgent | 3 | 0 | 7 | 2 | 4 | Khóa collection rõ. Cần xác minh khóa thuộc tính RAM trên instance. Hai mô tả kho cho cùng lệnh unlink tạo một ca |
| OpenClaw | 1.023 | 0 | 1.376 | 0 | 694 | JS nhận nhiều primitive file. Đường qua plugin, index, builder SQL và nén chưa cho bằng chứng tương ứng trong W/K/R |

Ở Hermes, **1/1.186 = 0,084%** là tỷ lệ dòng R được bộ phân tích tĩnh gắn cờ trực tiếp. Năm nguồn file được chọn bằng điều kiện khác. Khi chạy, bốn nguồn xuất hiện ở role system và file liên kết ở role tool. Không thể dùng hai con số này để tính độ nhạy. OpenClaw có 145 cạnh StoreFlow ở lượt cũ, còn lượt ghép chặt hơn trả 0. Muốn xác nhận một chuỗi ghi–đọc phải theo đúng kho và đúng bản ghi.

**Nguồn và phiên bản.** DOCX Hermes dẫn revision 70c5359. Chưa xác nhận toàn bộ snapshot D:/hsub đồng nhất với revision đó. Adapter đối chiếu các nguồn liên quan. DOCX OpenClaw dẫn 059db8a7, còn checkout và database dùng f11b08c5. Do đó vị trí lệch hoặc vắng trong CSV được ghi là chưa thiết lập. ResearchAgent đối chiếu hash bản nguồn đã phân tích. A của lượt đầy đủ giữ số R cũ (Hermes 1.600, ResearchAgent 12), còn plan dùng R cập nhật (1.186 và 7). [DOCX Hermes](../../Hermes_WKRA.docx) · [DOCX OpenClaw](../../OpenClaw_WKRA.docx) · [Đối chiếu Hermes](../hermes_v4/assessment.json) · [Đối chiếu OpenClaw](../openclaw_js_v3/assessment.json) · [Manifest ResearchAgent](../researchagent_v2/source-hashes.json)

### 2.1. Xây phần II từ mã nguồn như thế nào?

Có hai loại database trong thí nghiệm. **Database CodeQL** chứa thông tin trích xuất từ mã nguồn, như hàm nào gọi hàm nào và giá trị nào đi vào một đối số. **Database SQLite của OpenClaw** chứa dữ liệu bộ nhớ do agent thực sự ghi khi chạy. Truy vấn một database giúp chọn nơi cần đặt phép đo; mở lại database kia giúp kiểm tra dữ liệu có tồn tại sau khi đóng kết nối.

| Thành phần được xây dựng | Cách hoạt động trong mã | Hiểu qua một ví dụ |
|---|---|---|
| Bộ nhận diện thao tác | Bộ Python mô tả các thao tác đọc/ghi cơ sở, sau đó xét hàm bao quanh khi có thể nối dữ liệu qua tham số hoặc giá trị trả về. Mỗi vị trí có loại kho và khóa kho. Bộ JS/TS có mô hình API riêng | Thấy hàm tên “save” chưa đủ biết nó lưu gì. Nếu đối số đi tới lệnh ghi file, ta có căn cứ xem xét việc lưu file. Nếu đường dẫn chỉ là biến do bên gọi truyền vào, file cụ thể vẫn chưa biết |
| Đường gọi | WritePaths ghi điểm vào, vị trí gọi, thao tác và loại cạnh gọi ở điểm vào. ReadPaths còn phân loại ngữ cảnh của lần đọc theo đường đi | Cùng một hàm đọc file có thể chạy khi mở phiên hoặc khi người dùng gọi tool. Muốn biết thời điểm, cần nhìn xem ai đã gọi nó và gọi ở đâu |
| Luồng dữ liệu | Quy tắc theo giá trị từ nơi phát sinh, qua phép gán, đối số hoặc giá trị trả về, tới nơi sử dụng. R của Python tách bằng chứng tới đối số LLM khỏi bằng chứng tới hàm dựng prompt hoặc trường chứa prompt | Hai hàm cùng chạy trong một lượt vẫn có thể dùng hai đoạn văn khác nhau. Muốn kết luận ghi chú vào request, phải nối được nội dung đọc với dữ liệu chuẩn bị gửi |
| Chạy và xuất kết quả | Trình chạy lưu bộ truy vấn và mã băm, chạy từng query trên database đã chọn, ghi kết quả nhị phân BQRS rồi giải mã thành CSV. Trạng thái chạy và thời gian nằm ở file riêng | Có thể mở đúng bảng R của một lượt, biết query đã chạy xong và kiểm tra vì sao bảng ấy khác lượt trước. Một query chưa chạy xong khác với một query chạy xong và trả về 0 dòng |

[Quy tắc đọc/ghi Python](../../core/AgentCore.qll) · [Phân loại ngữ cảnh đọc](../../core/ReadContexts.qll) · [Truy vấn đường ghi](../../core/WritePaths.ql) · [Trình chạy và giải mã kết quả](../../run-checked.ps1)

### 2.2. Cách đọc một dòng W, K, R và bản tổng hợp A

| Ký hiệu | Dự án tính gì? | Nên hiểu kết quả thế nào? |
|---|---|---|
| **W** — ghi | Vị trí và hàm ghi, loại kho β, khóa kho store, cách cập nhật σ. Với Python, τ=1 khi phân tích nối được một nguồn thuộc nhóm đang xét tới dữ liệu ghi | Hai dòng có cùng β=file vẫn có thể ghi hai file khác nhau. Ngược lại, thêm và sửa một mục có thể đi qua cùng một dòng ghi file. Vì vậy cần thêm bằng chứng ở điểm gọi |
| **K** — nén hoặc biến đổi | Tìm điểm gọi có khả năng nén, thu điều kiện kích hoạt θ và cách biến đổi μ. KStruct cho góc nhìn cấu trúc; K của Python xét thêm luồng vào bước nén để tính ν | Trong Hermes, “sau tool” và “khi tràn context” là hai lý do gọi bộ nén. Nhãn cho biết nên tạo tình huống nào. Muốn biết lịch sử mới ngắn hơn và còn nội dung gì phải đo đầu ra |
| **R** — đọc | Ghi cách truy hồi ρ, ngữ cảnh ι và dấu hiệu dữ liệu tới LLM. Chẳng hạn, quy tắc Python có thể nhận ra lần gọi ở đầu phiên nếu nó nằm ngoài vòng lặp và luồng điều khiển phải đi qua nó trước lời gọi LLM trong vòng lặp | Đọc toàn bộ MEMORY.md lúc mở phiên khác với tìm một mục theo ý nghĩa câu hỏi. Trường to_llm=0 cho biết query chưa chứng minh được đường đến đối số LLM. Vai trò system, user hay tool cần được kiểm tra trên request |
| **Ω** — xoá | Ghi vị trí thao tác xoá, loại kho và dấu hiệu có thể tới thao tác từ điểm vào | ResearchAgent có hai dòng mô tả khóa kho cho cùng một lệnh xoá file. Một ca dọn phiên cũ kiểm cả hai mô tả. Việc gọi được hàm dọn bằng tay vẫn để ngỏ câu hỏi agent có tự chạy nó theo lịch hay không |
| **A** — tổng hợp | Bộ tổng hợp ghép cặp (β, store) của W với R có to_llm=1, bỏ khóa chưa định danh đủ rõ. Nếu có Ω trên cùng khóa, nó ghi nhận thêm ứng viên xoá. Các trường kiến trúc chưa suy được giữ null | Với collection agent_memory, có thể đặt câu hỏi cụ thể “xoá collection rồi mở lại thì ghi chú còn xuất hiện trong request không?”. Một tên biến chung kiểu path chưa đủ để hỏi cùng câu đó về hai file |

Ví dụ một dòng R thật của ResearchAgent có vị trí **agent/embedding.py:69**, hàm **search**, khóa **coll:agent_memory**, chiến lược **semantic** và **to_llm=1**. Đọc bằng lời: kết quả tìm theo ý nghĩa câu hỏi trong collection này có đường tĩnh tới đầu vào mô hình. Dòng W ở **agent/embedding.py:65** cũng mang khóa ấy. Hai dòng cho phép sinh ca ghi–đọc; việc chạy ở mục 5 mới xác nhận ghi chú nào được chọn và nó xuất hiện ở role nào. [W](../../core/W.ql) · [K](../../core/K.ql) · [R](../../core/R.ql) · [Cách tổng hợp A](../../aggregate_safe.py) · [Hai dòng bằng chứng trong plan](researchagent-plan.json)

### 2.3. Phần III biến phát hiện thành một phép thử ra sao?

| Bước | Cách xây dựng | Giải thích dễ hiểu |
|---|---|---|
| 1. Chọn ứng viên | Bộ sinh đọc đúng các bảng của từng agent rồi kiểm điều kiện của từng loại ca. Ví dụ ca chỉ mục OpenClaw cần đúng hàm ghi, bảng đích và hàm đọc. Quy tắc bỏ qua cặp có nhiều điểm ghi phù hợp gây mơ hồ | Nếu có hai chỗ đều có vẻ đúng, bộ sinh cần thêm bằng chứng trước khi chọn chỗ để thử |
| 2. Ghi kế hoạch | Mỗi ca lưu bằng chứng, thao tác chuẩn bị, điều cần kiểm, các oracle và adapter. ID hiện được tạo từ tên agent và 16 ký tự đầu của mã băm SHA-256 trên danh sách bằng chứng chính. Mã băm của từng file đầu vào được lưu riêng | ID giúp tra từ kết quả về đúng ca. Mã băm file giúp phát hiện bảng đã thay đổi. Nếu bằng chứng chính gồm số dòng và số dòng thay đổi, ID cũng có thể đổi |
| 3. Chuẩn bị môi trường | **Fixture** là tập điều kiện ban đầu, ví dụ thư mục tạm, hai ghi chú phân biệt được và một phiên mới. **Adapter** là đoạn mã biết cách gọi chức năng của agent và quan sát kết quả ở đúng nơi | Cùng yêu cầu “mở lại và tìm ghi chú”, Hermes cần thư mục chứa MEMORY.md, ResearchAgent cần collection, còn OpenClaw cần chỉ mục SQLite. Dùng chung cách đặt câu hỏi vẫn cần ba cách thực hiện |
| 4. Đặt đối chứng | Adapter thay đổi một điều kiện có ý nghĩa, ví dụ bật/tắt nguồn, đổi câu hỏi, mở phiên mới hoặc đổi hướng vector. Sau đó so cả trường hợp có dữ liệu lẫn trường hợp được dự đoán không chứa dữ liệu ấy | Một bộ tìm kiếm luôn trả mục đầu tiên vẫn có thể trả lời đúng một câu. Hỏi thêm câu thứ hai mà đáp án thuộc mục khác sẽ làm lộ sai lệch |
| 5. Ghi kết quả | **Oracle** là điều kiện quyết định phép đo có đạt hay không. Runner sinh lại plan trước khi chạy, nhận các quan sát từ adapter và so với oracle mà ca yêu cầu. Phụ lục nối các quan sát với bằng chứng phần II | Thông báo API trả về “thành công” chỉ là bước trung gian. Với ca patch Hermes, điều kiện đạt còn yêu cầu đi qua đúng dòng ghi và mở lại thấy đúng toàn bộ danh sách |

**Phần tự động** gồm đọc bảng, chọn ứng viên theo quy tắc, tạo plan, chạy ca, đối chiếu oracle và sinh phụ lục. **Phần người xây dựng cung cấp** gồm ý nghĩa của từng thao tác, cách khởi tạo agent, điểm gọi thật, dữ liệu đối chứng và điều kiện đạt. Vì vậy một agent mới có kết quả CodeQL vẫn cần đối chiếu kiến trúc trước khi tái sử dụng adapter. [Bộ sinh và runner](../../phase3/cases.py) · [Mã đối chiếu phụ lục](../../phase3/coverage_audit.py)

## 3. Các vòng sửa và kiểm tra lại

| Vòng | Phát hiện | Thay đổi và phép kiểm |
|---|---|---|
| Ban đầu | 21/24 ca đạt oracle, 3 ca chỉ tới caller. Bộ sinh bỏ qua WritePaths cho thao tác file Hermes, Ω của file ResearchAgent và chọn nhánh dreaming theo số dòng | Mốc so sánh ở commit dca1ff5. Rà các ứng viên theo bảng thủ công và source |
| Vòng 1 | Nhiều thao tác Hermes hội tụ tại _mutate. Nhật ký ResearchAgent và tool ghi/sửa OpenClaw đã có sink | Thêm 5 ca Hermes cho thao tác đơn, batch và xoá. Thay bước nạp cache trực tiếp bằng invalidate_system_prompt thật. Thêm 2 ca ResearchAgent cho nhật ký và dọn file, 2 ca OpenClaw qua tool thật. Tổng 33 ca, 30 đạt oracle và 3 xác minh nhánh |
| Vòng 2 | Sink Hermes còn có hai điểm vào Journey. ResearchAgent có đường xoá khi lệch số chiều, khác đường clear. Bộ sinh dreaming phụ thuộc số dòng | Thêm 2 ca Journey và 1 ca khởi tạo lại vector. Chạy query JS FileWriteOperands trên database OpenClaw (130,59 giây chạy và 1,22 giây giải mã). Ba ca dreaming giữ ID cũ và chọn mode bằng hàm + biến đích. Hồi quy dời số dòng và đặt biến không liên quan vào dòng cũ vẫn chọn đúng nhánh |

Ví dụ, W tại tools/memory_tool_store.py:400 chỉ cho thấy một vị trí ghi file. WritePaths tại hermes_cli/journey.py:316 cho biết lệnh sửa Journey gọi edit_node và tới sink này. Fixture tạo hai mục, sửa qua CLI, theo dõi sink, mở lại kho và so cả hai mục. Riêng batch, cạnh tĩnh chỉ tới dispatcher chung. Hai thao tác do adapter cung cấp rồi được xác minh bằng trạng thái file. Đây là phần tri thức kiến trúc hiện còn phải khai báo thủ công.

Vòng tiếp theo tập trung vào index của OpenClaw. Việc đối chiếu hai revision chỉ ra rằng cùng thao tác ghi chunk được viết bằng hai kiểu API. Nhóm thử vì vậy bổ sung truy vấn riêng cho từng kiểu và giữ nguyên điều kiện xác minh khi chạy: tìm lại đúng bản ghi đã lưu. Mục 6 trình bày cả hai nguồn và phép kiểm.

## 4. Hermes · đối chiếu từng mục DOCX

**Kho trên đĩa và bản đang dùng trong phiên.** Khi một mục được sửa, Hermes cần cập nhật đúng nội dung ở kho. Khi dựng prompt, agent có thể dùng bản đã nạp vào phiên. Vì hai việc này xảy ra ở hai thời điểm, báo cáo tách phép thử ghi (W 1.6) và phép thử làm mới prompt (R 3.2). Dưới đây là hai ca riêng trong bộ chạy.

| Thao tác thực tế | Điều quan sát được | Vì sao cần bước này? |
|---|---|---|
| Ca patch tạo hai mục “Catalog guard entry” và “Catalog blue label”, rồi yêu cầu đổi riêng từ “blue” thành “green” qua memory tool | Trong thời gian gọi patch, bộ theo dõi thấy Python thực thi dòng 400 đã chọn từ W. Một MemoryStore mới đọc lại được đúng hai mục, mục thứ hai thành “Catalog green label” | Đọc lại bằng đối tượng mới kiểm được dữ liệu đã lưu. Giữ nguyên mục thứ nhất kiểm được lỗi sửa nhầm hoặc ghi mất hàng bên cạnh |
| Ca cache nạp mã thử từ file rồi thay nội dung file bằng mã mới, trong khi phiên vẫn giữ bản đã nạp | Prompt dựng trước khi làm mới còn chứa mã cũ. Sau khi gọi invalidate_system_prompt và dựng lại, prompt chứa mã mới | Nếu người dùng vừa sửa file mà agent vẫn dùng nội dung cũ, phép thử xác định được ranh giới cần kiểm tra là lúc làm mới phiên |
| Trong cùng ca bộ nhớ, phép đo SDK so sánh khi bật và tắt nguồn | Mã xuất hiện ở role system khi bật và biến mất khi tắt. Ở phép hỏi lại riêng bằng Qwen, mô hình không trả đúng mã trong cả hai lượt | Quan sát request trả lời câu hỏi “mô hình đã nhận dữ liệu nào?”. Quan sát câu trả lời mới trả lời được “mô hình đã dùng dữ liệu ấy ra sao?” |

[Adapter ghi và mở lại kho](../../phase3/hermes_store.py) · [Phép đo cache](../session-prompt/check_session_payload.py) · [Kết quả Hermes](hermes-run.json)

**Bộ thử nén tách “khi nào gọi” khỏi “sau đó dữ liệu thành gì”.** Chẳng hạn, ở K 2.3, adapter kích hoạt nhánh sau khi dùng tool rồi kiểm caller và nhãn trigger. Nó cho hai lịch sử đi qua cơ chế nén của Hermes: một có mã danh mục, một đối chứng không có mã. Hàm tạo câu tóm tắt được thay bằng hàm cục bộ có kết quả biết trước: nó chỉ giữ mã khi nhận được mã trong phần lịch sử chuyển tới nó. Sau khi nén, adapter yêu cầu số tin nhắn giảm, có tin nhắn được đánh dấu là bản tóm tắt, và mã xuất hiện đúng ở lượt có mã. Nhờ vậy có thể phát hiện cả trường hợp **đã gọi đúng bộ nén nhưng truyền sai đoạn lịch sử**. Chất lượng câu tóm tắt do mô hình thật sinh ra là một câu hỏi khác, chưa được đo ở đây. [Adapter các nhánh nén](../../phase3/hermes_compression.py)

Các mã ngắn là tám ký tự đầu sau tiền tố agent. Phụ lục 1 chứa ID đầy đủ. Dấu “—” nghĩa là chưa có ca thực hiện đúng hành vi đó.

| Mục | ID ca | Hành vi đã thấy hoặc bằng chứng còn thiếu |
|---|---|---|
| W 1.2 Batch add | 74babea2 | Gọi batch thật. Mở lại thấy đúng mục cũ và hai mục mới |
| W 1.3 Batch patch | a89643d4 | Sửa đoạn và thêm mục cùng batch. So chính xác danh sách sau khi mở lại |
| W 1.5 Add đơn | 6c03737e | Gọi public tool, đi qua sink và thêm đúng một mục |
| W 1.6 Patch đơn | d6cb18a3 | Đổi một đoạn trong mục. Phần còn lại và mục bên cạnh được giữ |
| W 1.8 Review nền thêm mục | — | Dùng chung sink với add. Cạnh đang dùng chưa phân biệt lần chạy do review nền khởi phát |
| W 1.9 Batch sau duyệt | — | Ca batch chạy foreground. Chưa nối bản pending với quyết định duyệt và lần ghi cụ thể |
| W 1.10 Ghi đơn sau duyệt | — | Ca add/patch đạt ở API thông thường. Thiếu tương quan đề xuất–quyết định–commit |
| W 1.11 Replace cũ | — | Cổng công khai hiện từ chối replace. Replay đề xuất cũ cần fixture tương thích lịch sử |
| W 1.12 Journey CLI | ce7d549d | Chạy handler CLI, cấp dữ liệu nhập cho editor. Quan sát sink và file mở lại |
| W 1.13 Journey dashboard | 12ce26d6 | Gọi handler async với request model thật. Quan sát sink trong worker và file mở lại. UI, HTTP và quyền ở gateway còn ngoài phép đo |
| K 2.1 Ngưỡng đầu lượt | e7c6273a | Qua caller turn_start_threshold. Tóm tắt ngắn hơn và marker khớp đối chứng |
| K 2.2 Trước API | 588ec4d8 | Quan sát caller pre_api và đầu ra tóm tắt |
| K 2.3 Sau tool | 1a6c475d | Quan sát caller post_tool và đầu ra tóm tắt |
| K 2.4 Sau khoảng nghỉ | 9dd222e1 | Kích hoạt nhánh idle và so hai lịch sử |
| K 2.5 Overflow | b5ba8ac3, 6c6f3605 | Hai vị trí xử lý tràn đạt kiểm tra caller và đầu ra. Tính một cơ chế |
| K 2.6 Thủ công | c877432b | Chạy compress_now, đối chiếu preview với bước thực thi |
| K 2.7 Bảo trì theo engine | ea577523 | Caller engine_preflight đi vào bộ nén trong cấu hình thử |
| R 3.1 Nạp khi khởi tạo | 51f8de4a | Khởi tạo AIAgent trên home đã ghi, theo dõi dòng đọc và request SDK |
| R 3.2 Nạp sau làm mới | 51f8de4a | Đổi file trên đĩa. Cache giữ mã cũ. Gọi invalidate_system_prompt thật rồi dựng lại thấy mã mới |
| R 3.3 Snapshot vào prompt | 51f8de4a | Quan sát snapshot, role system và đối chứng tắt target |
| R 3.4 Tìm phiên bằng query | — | Chưa ghép dispatcher tìm kiếm, truy vấn DB và kết quả tool. Ca SQLite gateway phát lại lịch sử fixture |
| R 3.5 Liệt kê phiên gần đây | — | Chưa tách nhánh browse theo tham số và thứ tự thời gian |
| R 3.6 Đọc phiên theo ID | — | Chưa tách nhánh read_scoped và định danh phiên trong kết quả |
| R 3.7 Đọc quanh message | — | Chưa nối nhánh scroll với anchor và cửa sổ kết quả |
| R 3.8 Block provider | — | Phụ thuộc provider và cấu hình expose. Adapter kho tích hợp chưa kích hoạt provider riêng |

**Các mục phụ.** W 1.1 là các guard chung, W 1.4 là trạng thái cuối batch, W 1.7 là chọn mục/đoạn, W 1.14 là pending/backup. Các ca đã đi qua một số guard, kiểm kết quả cuối batch và patch đúng đoạn. Chưa quét giới hạn dung lượng, xung đột, rollback và backup. K 2.8 là công thức ngưỡng và xử lý nguồn, K 2.9 là hook trước nén. Các ca trigger dùng backend tóm tắt cục bộ, chưa xác minh toàn bộ công thức, lọc nguồn hay plugin hook. Sáu mục phụ này nằm ngoài mẫu số 25.

Các ca Hermes ngoài phép đếm chính cũng cho biết biên của kiến trúc. Skill cục bộ (2c7ec126), skill plugin (523f1474) và roster (3e578570) đều đưa mã vào system. File liên kết (f4b8bf82) đưa mã vào tool. Gateway có thêm nén vệ sinh lượt (2db82b27) và nén lịch sử thủ công (32c84218). Ba ca chuyển giao cho Codex gồm vệ sinh gateway (74866a72), nén native (7be4bded) và lệnh gateway (c59ae94e). Cả ba chưa cung cấp output để đo O_K.

| Phạm vi A | Bằng chứng | Khoảng trống |
|---|---|---|
| 4.1 MEMORY/USER | Ghi/sửa/xoá tường minh trên MEMORY.md, mở lại và đưa snapshot vào prompt. Ca remove có ID 7ab7d55b | Mọi target, Journey delete, reset toàn file và vòng đời backup |
| 4.2 Context | 10 ca có đầu ra nén cục bộ. Ba ca Codex tới điểm chuyển giao | Đầu ra dịch vụ Codex, chất lượng tóm tắt tự do và việc xoá bản gốc trên đĩa |
| 4.3 Phiên | Ca 32c84218 ghi SQLite, nén gateway và phát lại transcript tới SDK | Bốn chế độ session search và retention/purge |
| 4.4 Provider/engine ngoài | Một trigger engine đi qua caller | Chưa cố định provider để đo backend, chính sách ghi/lọc và quên |

## 5. ResearchAgent · đối chiếu bằng mã nguồn

**Ba loại kho phục vụ ba câu hỏi khác nhau.** Lịch sử trong RAM giúp agent biết người dùng vừa nói gì ở phiên hiện tại. Collection vector giúp tìm lại một ghi chú theo ý nghĩa câu hỏi ở một instance mới. Nhật ký JSON lưu sự kiện đã xảy ra và có thể kiểm bằng cách mở file. Vì vậy phép đo RAM cần so hai phiên; phép đo vector cần hai chủ đề; phép đo nhật ký cần kiểm số lượng và thứ tự sự kiện.

**Theo ca 19fe6833 từ đầu đến cuối.** Adapter bắt đầu bằng collection trống rồi hỏi về đài quan sát Mặt Trăng. Sau đó nó lưu hai ghi chú qua API bộ nhớ thật: một ghi chú về tưới cây, một ghi chú về đài quan sát kèm mã thử. Trên instance mới, câu hỏi về đài quan sát phải tìm được mã trong kết quả đầu tiên; câu hỏi về tưới cây phải cho kết quả đầu tiên không chứa mã đó. Cuối cùng adapter quan sát danh sách tin nhắn mà SDK chuẩn bị gửi. Mã xuất hiện ở role **user**. Bước cuối xác định chính xác cách agent đưa kết quả truy hồi vào hội thoại. [Adapter ResearchAgent](../../phase3/research_memory.py) · [Kết quả từng phép đo](researchagent-run.json)

Phạm vi rà là ba lớp lưu trữ, bộ điều phối MemoryManager và EmbeddingLayer ở bản nguồn khớp manifest. Tỷ lệ 3/3 trả lời câu hỏi “đã chạm tới những kho nào?”. ResearchAgent đã tham gia quá trình xây rule và chưa có danh mục DOCX độc lập để ước lượng recall toàn hệ thống.

| Kho hoặc chức năng | ID ca | Hành vi và giới hạn |
|---|---|---|
| ShortTermMemory, add/get và cửa sổ | 9b96f4bb | Marker có mặt ở request khi còn trong cửa sổ. Mất sau khi bị đẩy ra và ở instance độc lập |
| ShortTermMemory.clear và to_gemini_format | — | Gán lại danh sách hoặc đổi biểu diễn. Chưa có dòng Ω/đường SDK riêng cho hai hàm này |
| LongTermMemory.save/recall, EmbeddingLayer.search | 19fe6833 | Ghi vector thật, tìm top-1 theo hai chủ đề. Mở agent mới rồi so role tại SDK |
| Peek collection | 19fe6833, 8e0b314e | Dùng để quan sát trạng thái. R.peek chưa trực tiếp kích hoạt sinh ca vì đây là scan chẩn đoán |
| Xoá collection theo yêu cầu | 8e0b314e | A ghi nhận ứng viên xoá cùng kho. Gọi clear thật và kiểm dữ liệu cùng request sau khi mở lại |
| Phục hồi sai số chiều | bdbc4eba | R khởi tạo và Ω cùng collection. Đưa vector hai chiều vào kho tạm, khởi tạo lại và so với lần mở kế tiếp trên dữ liệu tương thích |
| EpisodicMemory.record và giới hạn log | ed30cbe7 | on_tool_call ghi log thật. Với giới hạn 5, file giữ đủ 5 sự kiện. Sự kiện thứ 6 làm log giữ 4 sự kiện mới nhất |
| Cleanup theo tuổi | cacc0c55 | Gọi helper thật. Một file cũ bị xoá, file gần đây và file ngoài mẫu còn nguyên. Lần gọi thứ hai xoá 0. CodeQL ghi reachable=0. Chưa chứng minh có lịch tự dọn |
| Nhánh điều phối | một phần | Đã gọi chat, on_tool_call và API save. Điều kiện important=True/False khi lưu đầu ra và fallback khi backend lỗi chưa có ca đối chứng riêng. Ca log dùng manager chỉ gắn lớp episodic |
| Ba R đọc file đầu vào/ảnh/tool | — | _handle_file, _handle_image và _read_file nhận đường dẫn từ caller. Chưa có bằng chứng chúng đọc lại đúng kho nhớ đã ghi |

## 6. OpenClaw · đối chiếu từng mục của DOCX

### Điều gì đã thay đổi khi kiểm tra đúng phiên bản?

Đọc cây Git của cả hai commit cho thấy 26 cơ chế dẫn đến **49 cặp cơ chế–đường dẫn**, tương ứng **36 file khác nhau**. Trong số 36 file, 25 file còn cùng đường dẫn nhưng nội dung đã đổi, 11 file vắng ở đường dẫn cũ. Không file nào có cùng Git blob ở hai commit. Một file có thể được nhiều mục dẫn nên khi tính theo 49 cặp, hai con số lần lượt là 30 và 19. Chỉ so số dòng đã bỏ sót ba cơ chế ghi index. Việc file đổi tên hoặc biến mất cũng chưa đủ để kết luận cơ chế vẫn tồn tại; cần tìm thao tác và kiểm kết quả trên phiên bản đang chạy. [Đối chiếu hai cây Git theo từng mục](openclaw-revision-comparison.json)

| Mốc kiểm tra | Cách kiểm | Kết quả dùng được |
|---|---|---|
| Commit DOCX 059db8a7 | Lấy đúng file manager-chunk-writer.ts, so Git blob e43bc2d5, tạo database chỉ gồm file nguồn này và chạy BuilderTableSites | Ba lời gọi insertInto trong writeMemoryChunks lần lượt ghi bảng chunk, metadata và provenance. Đây là bằng chứng tĩnh của chính file mà DOCX dẫn |
| Snapshot runtime f11b08c5 | Chạy PreparedTableSites trên database OpenClaw đầy đủ. Truy vấn lấy động từ SQL, bảng viết trực tiếp hoặc biến tên bảng, hàm bao ngoài callback và vị trí prepare | 450 dòng ứng viên. Bộ sinh dùng 5 vị trí riêng biệt gồm 3 INSERT và 2 SELECT. 445 dòng còn lại chưa ghép với ca. Câu query chạy 146,88 giây, giải mã mất 1,52 giây |
| Mở lại cùng DB qua backend | Chạy writer và schema thật trên SQLite tạm, ghi hai chunk, thay nội dung của một path, đóng và mở lại DB ở chế độ chỉ đọc. Gửi hai vector truy vấn vuông góc nhau | Cả ba ca mới đạt. Mỗi ca đối chiếu dòng prepare thực thi với vị trí đã chọn, so đúng ID, path và snippet của hit. Ca metadata và provenance còn kiểm các cột đặc thù theo ID |

Ví dụ, hai chunk mang nội dung danh mục và tưới cây. Khi cập nhật mục danh mục, DB mở lại chỉ còn hai chunk hiện hành. Truy vấn thứ nhất trả nội dung danh mục mới ở dòng 3; truy vấn thứ hai trả mục tưới cây. Nếu backend luôn trả bản ghi đầu tiên, đối chứng thứ hai sẽ thất bại. Nếu metadata của hai mục bị đảo, kiểm tra importance theo ID sẽ thất bại dù cả hai bảng đều có dữ liệu. [SQL ở commit DOCX](../openclaw-doc-writer/BuilderTableSites.csv) · [SQL ở snapshot runtime](../openclaw-prepared-final/PreparedTableSites.csv) · [Kết quả từng ca](openclaw-run.json)

### Bảng bao phủ 26 cơ chế

Để đọc ba ca index dưới đây, có thể theo dõi một câu duy nhất trong fixture: **“Lunar catalog record”**. Một **chunk** là đoạn văn được lập chỉ mục; ở đây đoạn văn mang đường dẫn memory/catalog.md và khoảng dòng 3–3. **Embedding** là dãy số dùng để so độ gần. Fixture gán đoạn danh mục vector [1, 0] và đoạn tưới cây [0, 1]. Hai hướng vuông góc giúp biết trước mục nào phải đứng đầu khi backend dùng phép so cosine. Điều này cho phép kiểm thuật toán truy hồi độc lập với chất lượng mô hình tạo vector.

| Muốn biết gì về cùng đoạn văn? | Đọc ở đâu trong phép thử? | Kết quả kỳ vọng và ý nghĩa |
|---|---|---|
| Đoạn nào đã thực sự được lưu? | Sau khi đóng kết nối ghi, mở lại SQLite chỉ đọc và lấy hàng trong memory_index_chunks | Hàng danh mục chứa nguyên văn “Lunar catalog record” và vector [1, 0]. Tổng cộng còn hai hàng sau khi đã cập nhật, giúp phát hiện trường hợp giữ thừa phiên bản cũ |
| Thuộc tính có gắn đúng đoạn không? | Dùng ID của chính hàng danh mục để tìm trong memory_index_chunk_recall_metadata | Importance là 7, còn mục tưới cây là 2. Kết quả xác nhận thuộc tính không bị gắn nhầm khi ghi. Mức 7 là dữ liệu thử do fixture cấp |
| Thông tin nguồn có đi cùng kết quả không? | Tra bảng provenance bằng cùng ID rồi đọc kết quả từ searchVector | Đoạn danh mục giữ owner/interactive. Đoạn đối chứng thiếu thông tin nguồn nhận giá trị mặc định untrusted/unknown. Backend trả thông tin tương ứng với ID thắng ở mỗi truy vấn |

Ba phép đo dùng cùng cách dựng index nhưng trả lời ba câu hỏi khác nhau về cùng bản ghi. Cả ba dừng sau khi quan sát hàng trong SQLite và kết quả backend. Để xác nhận người dùng hoặc mô hình thực sự nhận đoạn văn ấy qua memory_search, còn cần phép đo ở đầu ra tool và ở request SDK. [Adapter và các điều kiện kiểm tra](../../phase3/openclaw_index.mjs)

| Mục | ID ca | Hành vi đã thấy hoặc bằng chứng còn thiếu |
|---|---|---|
| W01 Tool write | e40e4ae3 | Tool thật ghi MEMORY.md trong workspace. Nội dung giống hệt tránh sink. Nội dung mới ghi đúng một lần và đọc lại đúng byte |
| W02 Tool edit | 640d60bc | Thuật toán sửa đoạn thật. So no-op, số lần qua sink và dòng lân cận được giữ |
| W03 Apply patch tại chỗ | — | Wrapper áp dụng patch chưa ánh xạ tới sink ghi và path bộ nhớ |
| W04 Flush daily note trên host | — | Đường host dùng root.append. Điểm fs.writeFile trong cùng khu vực chưa chứng minh nhánh host chạy |
| W05 Flush qua sandbox | — | bridge.writeFile có receiver và vòng đời riêng. Chưa nối đọc trước–ghi sau qua bridge |
| W06 Dreaming rewrite MEMORY | — | Ba ca dreaming ghi daily/report. Chưa quan sát lần áp dụng rewrite lên MEMORY.md |
| W07 Fallback thêm section | — | Chưa có bằng chứng đi qua fallback khi proposal rewrite không được chọn |
| W08 Fallback atomic write | — | Chưa ghép lỗi rename và lần ghi tại chỗ trên cùng file |
| W09 Ingestion corpus phiên | — | Chưa theo được từ ingestion qua adapter DB tới đúng bản ghi phiên |
| W10 Ghi text/embedding chunk | 0061fa87 | Sau ghi lại cùng path, đóng và mở DB chỉ đọc, hai chunk hiện hành còn đúng text và embedding. Backend truy hồi đúng ID và đoạn văn |
| W11 Metadata recall | 2142fb27 | Tra theo chunk_id xác nhận importance, triggers và project_key; đối chứng chunk khác có importance khác |
| W12 Provenance chunk | a1195d08 | Bản có nguồn rõ giữ owner/interactive và mốc thời gian; bản thiếu nguồn nhận untrusted/unknown. Hit tìm kiếm trả lại nguồn của đúng ID |
| W13 Standing intent create | — | Đường kernel tạo intent chưa nối tới kho và khóa intent kiểm được |
| W14 Checkpoint compaction | — | Chưa ghép kết quả compaction với checkpoint đã commit cho cùng phiên |
| W15 Hook snapshot phiên | — | Hook và đường dẫn file snapshot chưa nối vào cùng điểm ghi tại revision đang chạy |
| K01 Nén lịch sử | — | K.csv rỗng. Chưa nhận ra caller nén lịch sử qua package |
| K02 Nén prefix | — | Chưa phân biệt nhánh split/prefix với nén đầy đủ lịch sử |
| K03 Thủ công/phục hồi | — | Chưa có cạnh K phân biệt lệnh thủ công và điều kiện phục hồi |
| K04 Dreaming có lọc | — | Báo cáo Markdown là đầu ra trình bày. Chưa đo bước chọn/lọc candidate trước promotion |
| K05 Embedding khi index | — | Bộ K chưa biểu diễn phép biến đổi embedding bổ trợ |
| R01 MEMORY/USER vào prompt | — | Chưa nối bootstrap và nội dung prompt qua biên package |
| R02 Memory search | Một phần, 0061fa87 | Backend searchVector trả đúng ID, path, dải dòng và snippet với hai hướng truy vấn. Chưa đo lời gọi memory_search, bộ lọc phiên và tool response, nên chưa tính R02 vào tử số |
| R03 Memory get | — | Chưa ghép path, dải dòng đọc và kết quả trả về |
| R04 Active Memory | — | Chưa theo luồng recall tự động của plugin vào request |
| R05 Liệt kê intent | — | Chưa nhận ra truy vấn list và phạm vi của kho intent |
| R06 Khớp sự kiện | — | Chưa liên kết sự kiện, điều kiện match và intent trả về |

**Ba ca ngoài mẫu số** là ghi block inline (9aa5d376), ghi báo cáo tách riêng (e2b3c7be) và ghi deep report (2c21eac3). Chúng kiểm tra đúng nhánh với file thật. Fixture thay phần thời gian, host event và cập nhật DREAMS.md. Với hai workspace tool, module thao tác, chọn đoạn, hàng đợi và kiểm byte chạy thật. Fixture thay giao diện, schema và phần trình bày diff. Chưa chạy toàn ứng dụng từ chat đến tool. Ở tầng A đã quan sát workspace và quan hệ chunk–metadata–provenance trong index. Đầu vào từ corpus, kết quả qua plugin, xoá/retention và các chỉ số Δ, Γ, Ω, Λ toàn cấu hình còn thiếu phép đo.

## 7. Kết luận và bước nghiên cứu tiếp theo

**Phần II** phát hiện được nhiều vị trí và một số quan hệ dùng được để sinh thử nghiệm. Các dòng chung sink hoặc khác vai trò làm số dòng cao hơn nhiều số cơ chế. **Phần III** hiện sinh lại được 39 ca đặc thù, có đối chứng trên cả ba agent. Việc chạy lại bổ sung bằng chứng cho ghi thường, hai điểm vào Journey, làm mới cache, nhật ký JSON, phục hồi vector và tool sửa file. Tỷ lệ 36/39 chỉ mô tả các oracle mà bộ ca hiện tại đặt ra.

**Mức so với thiết kế II–III.** Thiết kế đường đầy đủ yêu cầu có luồng taint tới W, R tiêu thụ đúng kho, và nếu có K thì K nằm trên đường dữ liệu liên quan. Ca riêng ở W hoặc K chỉ kiểm chứng một mắt xích. Ví dụ W _mutate của Hermes có τ=0 ở lượt tĩnh dù khi thử tool ghi đúng file. SQLite gateway có quan sát cả ba tầng trong fixture, còn cách nối các API và bộ tóm tắt vẫn được kiểm soát. Qwen cục bộ ở phép hỏi lại Hermes không trả đúng mã ở cả lượt bật và tắt bộ nhớ, dù mã có mặt trong request ở lượt bật. Chưa có căn cứ cho điểm kiến trúc Λ, tỷ lệ thành công đầu cuối hoặc độ chính xác trên agent chưa thấy.

**Ưu tiên tiếp theo là hoàn tất R02 của OpenClaw.** Dùng cặp ghi–đọc đã đo ở SQLite để kiểm tra đường qua tool memory_search và bộ lọc phiên. Mục 8 nêu thứ tự thực hiện và điều kiện nghiệm thu. Với Hermes, bốn chế độ session search dùng chung dispatcher nên cần nhận diện tham số và đo kết quả theo từng mode. Các nhánh nền/phê duyệt cần một vòng đời đề xuất hợp lệ, đối chiếu được từ lúc tạo tới lúc áp dụng. Sau khi cố định rule, dùng một agent và bảng đối chiếu độc lập để đánh giá tính tổng quát. DocAgent hiện có kết quả tĩnh riêng (W=2, K=1, R=2), chưa nằm trong ba bộ testcase runtime được tổng kết ở đây.

[Mã sinh và chạy ca](../../phase3/cases.py) · [Truy vấn JS mới](../../core-js/FileWriteOperands.ql) · [Hướng dẫn tái lập](../../phase3/README.md) · [Lượt đối chứng DocAgent](../docagent_holdout/assessment.json)

## 8. Vì sao còn thiếu và làm gì tiếp theo?

### Những giới hạn ảnh hưởng đến kết luận hiện tại

| Giới hạn | Ví dụ đã kiểm | Hệ quả khi báo cáo |
|---|---|---|
| Cùng hành vi nghiệp vụ có hai cách cài đặt | Bản DOCX dùng insertInto và mã hoá embedding trước khi ghi. Bản runtime dùng db.prepare và JSON.stringify. Schema, cách xử lý khi thiếu embedding và nhánh xung đột có thể khác | W10–W12 được tính ở mức ghi đúng loại dữ liệu trên bản runtime. Ba dòng đối chiếu tĩnh ở bản DOCX không thay thế lượt chạy runtime tại commit đó |
| Nhận diện câu SQL mới chỉ là điều kiện chọn ứng viên | PreparedTableSites đọc được literal, đoạn template và tên biến cạnh INTO/FROM. Nó không chứng minh mọi phương thức tên prepare đều dùng SQLite và chưa giải mọi câu SQL được ráp qua nhiều hàm | Chỉ năm dòng có adapter và quan sát trên cùng DB được dùng làm bằng chứng trực tiếp. Chưa thể lấy 5/450 làm precision |
| Bộ sinh còn cần liên kết thủ công | Adapter biết writeChunks và searchChunksByEmbedding thuộc module nào. Biến tên bảng metadata/provenance chỉ được xác nhận thành bảng cụ thể khi chạy với hằng từ đúng source | Khi đổi module, tên biến hoặc có hai điểm phù hợp, bộ sinh có thể bỏ sót. Hồi quy kiểm tra trường hợp sai bảng, SELECT đổi thành DELETE và hai writer mơ hồ |
| Phép đo bắt đầu ở writer của index | Fixture cấp sẵn chunk, vector hai chiều và giá trị metadata. SQLite, schema, giao dịch, cách tạo ID, writer, tính cosine và truy hồi fallback chạy từ bản nguồn đã chốt | Đã chứng minh dữ liệu được ghi và đọc lại. Chưa đo ingestion từ hội thoại, chất lượng model embedding, nhánh sqlite-vec, FTS hoặc logic tự tính mức quan trọng |
| Đường đọc dừng ở backend | searchVector trả được hit, nhưng memory_search còn gọi manager, áp dụng phạm vi phiên, rồi dựng kết quả tool. SDK là một ranh giới quan sát tiếp theo | Giữ R02 ở mức một phần. O_R theo định nghĩa của dự án vẫn cần quan sát request gửi model. Ba ca mới chỉ ghi O_W cùng các quan sát backend |
| Backend ghi báo cáo và backend sửa trí nhớ có đầu ra khác nhau | Ba ca dreaming thay nội dung báo cáo Markdown. Chưa đo nhánh chọn candidate, tạo proposal và áp dụng thay đổi vào MEMORY.md | Ba ca này không cộng cho W06, W07 hay K04. K.csv hiện rỗng trong khi tài liệu mô tả năm nhóm K |
| Mẫu số và cấu hình kiểm thử có giới hạn | OpenClaw đếm theo 26 hành vi trong DOCX; các plugin tuỳ chọn có thể tạo thêm đường. Hermes còn ba nhánh Codex chỉ có caller. ResearchAgent có ba loại kho nhưng chưa có danh mục đối chứng độc lập | 5/26 mô tả hành vi đối chiếu được trên snapshot OpenClaw. 8/8 chỉ mô tả ca đã sinh và chạy. Ở hai agent còn lại giữ nguyên số đo của lượt trước |

### Thứ tự thực hiện và tiêu chí nghiệm thu

| Ưu tiên | Việc cần làm | Điều kiện hoàn thành |
|---|---|---|
| 1 · Hoàn tất R02 ở mức tool | Dùng lại DB hai chunk. Khởi tạo memory_search của plugin với backend đọc DB đó. Gọi từ hai ngữ cảnh phiên hợp lệ, quan sát hit trước và sau bước lọc, rồi đối chiếu JSON tool trả về | Ghi được query, ID/path/dải dòng backend và đoạn văn trả về ở tool. Hai truy vấn chọn hai mục khác nhau, ca không có kết quả trả danh sách rỗng. Chỉ khi quan sát thêm request SDK mới đánh dấu O_R |
| 2 · Bổ sung R03 đọc theo dòng | Tạo MEMORY.md ba dòng bằng tool write. Gọi memory_get với from=2, lines=1 rồi lặp lại ở dòng 1 và trên file bộ nhớ chưa tạo. Theo đường từ tools.ts qua readAgentMemoryFile đến hàm dựng kết quả | Đúng path và đúng một dòng ở hai lần đọc, file thiếu có kết quả đúng hợp đồng. Bằng chứng ghi và đọc phải thuộc cùng workspace |
| 3 · Nối nguồn đầu vào với W09–W12 và K05 | Đưa hai tài liệu thường vào entry point ingestion. Ghi lại ID nguồn, chunk, vector và ID được index. So cập nhật một tài liệu với giữ nguyên tài liệu còn lại | Theo được một bản ghi từ nguồn tới index ở cả lần đầu và lần cập nhật. Chỉ tính K05 khi quan sát cả đầu vào lẫn đầu ra bước embedding |
| 4 · Tách các cơ chế file và dreaming | Với W03–W05, tách thao tác patch, append trên host và ghi qua bridge. Với W06–W08/K04, ghi nhận file trước/sau, candidate được chọn, nhánh áp dụng hoặc bỏ qua và đường fallback | Mỗi mục có một đối chứng làm thay đổi quyết định hoặc nhánh thực thi. Đối chiếu nội dung và đường dẫn file thật của từng mục. Báo cáo Markdown chỉ được dùng để đối chiếu phụ |
| 5 · Nén, intent và snapshot | Với K01–K03/W14, tạo lịch sử đủ dài và theo cùng session qua nén, prefix và checkpoint. Với W13/R05/R06, tạo hai intent, đọc danh sách và phát một sự kiện thường chỉ khớp một intent. Với W15, theo hook tới file phiên | Có cùng session ID hoặc intent ID ở hai đầu mỗi phép thử. Phân biệt gọi nhánh, có biến đổi dữ liệu và đã lưu dữ liệu. Ghi các mục còn thiếu R01/R04 tới khi quan sát được việc nạp vào prompt |
| 6 · Kiểm định tính tổng quát | Cố định rule, chọn một revision trước khi chạy. Cho người rà xây bảng hành vi độc lập. Chạy truy vấn và adapter trên agent chưa dùng để điều chỉnh rule | Công bố mẫu số, số khớp đúng, khớp sai, bỏ sót và chưa đủ bằng chứng theo từng loại W/K/R. Ghi riêng chi phí viết adapter để biết phần nào thực sự tái sử dụng được |

Bước 1 có chi phí bổ sung thấp nhất vì đã có DB, dữ liệu đối chứng và đường đọc backend. Điểm cần xác minh tiếp theo là **kết quả nào thực sự được plugin trả cho caller**. Thêm nhiều bản ghi vào fixture hiện tại chỉ lặp lại phép đo ở tầng đã có.
