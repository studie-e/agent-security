# Từ CodeQL đến testcase cho kiến trúc bộ nhớ của ba agent

**Đánh giá ngày 01/12/2026.** Bộ sinh đã tạo và chạy được testcase riêng cho từng agent. Hermes có bằng chứng thực thi cho cả bảy nhóm nén trong tài liệu. OpenClaw mới xác nhận hai cơ chế ghi của tài liệu. ResearchAgent có phép đo trên cả RAM, vector và nhật ký JSON. Độ phủ kiến trúc vì vậy thấp hơn nhiều so với tỷ lệ ca chạy đạt.

[Tra từng testcase, dòng CodeQL, lý do sinh và kết quả đo](case-trace.md) · [Tra từng dòng tĩnh, kể cả dòng không sinh ca](static-index.md) · [Bảng tra ngược đã nén](static-rows.csv.gz) · [Danh sách công việc](audit-todo.md)

## 1. Kết quả chính

| Agent | Ca trước → sau | Đạt phép đo | Chỉ tới nhánh gọi | Độ phủ hành vi đối chiếu |
|---|---:|---:|---:|---|
| Hermes | 18 → 25 | 22 | 3 | 16/25 mục W/K/R chính trong DOCX (64%). W 6/10, K 7/7, R 3/8 |
| ResearchAgent | 3 → 6 | 6 | 0 | Cả 3 loại kho có phép đo. Chi tiết các hành vi tại mục 5 |
| OpenClaw | 3 → 5 | 5 | 0 | 2/26 mục W/K/R trong DOCX (7,7%). W 2/15, K 0/5, R 0/6 |
| **Tổng** | **24 → 36** | **33** | **3** | Hai tài liệu cho hai kiến trúc. ResearchAgent đối chiếu mã nguồn |

“Phủ hành vi” nghĩa là chạy được thao tác cốt lõi của mục tài liệu và quan sát hệ quả ghi bên dưới. Các thuộc tính như quyền, nguồn dữ liệu, ngưỡng chính xác và mọi cấu hình cần bằng chứng riêng. Một mục có thể cần nhiều ca, một ca cũng có thể đo nhiều mục. Ví dụ Hermes có hai caller xử lý overflow, bốn nguồn skill/roster nằm ngoài danh mục bộ nhớ tích hợp và bốn chế độ tìm phiên chưa được thử. OpenClaw có năm ca đạt, nhưng ba ca ghi báo cáo dreaming nằm ngoài các mục W/K/R được tài liệu liệt kê.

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

## 3. Hai vòng sửa và kiểm tra lại

| Vòng | Phát hiện | Thay đổi và phép kiểm |
|---|---|---|
| Ban đầu | 21/24 ca đạt oracle, 3 ca chỉ tới caller. Bộ sinh bỏ qua WritePaths cho thao tác file Hermes, Ω của file ResearchAgent và chọn nhánh dreaming theo số dòng | Mốc so sánh ở commit dca1ff5. Rà các ứng viên theo bảng thủ công và source |
| Vòng 1 | Nhiều thao tác Hermes hội tụ tại _mutate. Nhật ký ResearchAgent và tool ghi/sửa OpenClaw đã có sink | Thêm 5 ca Hermes cho thao tác đơn, batch và xoá. Thay bước nạp cache trực tiếp bằng invalidate_system_prompt thật. Thêm 2 ca ResearchAgent cho nhật ký và dọn file, 2 ca OpenClaw qua tool thật. Tổng 33 ca, 30 đạt oracle và 3 xác minh nhánh |
| Vòng 2 | Sink Hermes còn có hai điểm vào Journey. ResearchAgent có đường xoá khi lệch số chiều, khác đường clear. Bộ sinh dreaming phụ thuộc số dòng | Thêm 2 ca Journey và 1 ca khởi tạo lại vector. Chạy query JS FileWriteOperands trên database OpenClaw (130,59 giây chạy và 1,22 giây giải mã). Ba ca dreaming giữ ID cũ và chọn mode bằng hàm + biến đích. Hồi quy dời số dòng và đặt biến không liên quan vào dòng cũ vẫn chọn đúng nhánh |

Ví dụ, W tại tools/memory_tool_store.py:400 chỉ cho thấy một vị trí ghi file. WritePaths tại hermes_cli/journey.py:316 cho biết lệnh sửa Journey gọi edit_node và tới sink này. Fixture tạo hai mục, sửa qua CLI, theo dõi sink, mở lại kho và so cả hai mục. Riêng batch, cạnh tĩnh chỉ tới dispatcher chung. Hai thao tác do adapter cung cấp rồi được xác minh bằng trạng thái file. Đây là phần tri thức kiến trúc hiện còn phải khai báo thủ công.

## 4. Hermes · đối chiếu từng mục DOCX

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
| W10 Ghi text/embedding chunk | — | Mô hình primitive file chưa nhận diện upsert chunk và cột embedding của index |
| W11 Metadata recall | — | Chưa định danh bảng/cột metadata và liên kết với chunk tương ứng |
| W12 Provenance chunk | — | Chưa có khóa quan hệ nguồn–chunk để đối chiếu sau khi ghi |
| W13 Standing intent create | — | Đường kernel tạo intent chưa nối tới kho và khóa intent kiểm được |
| W14 Checkpoint compaction | — | Chưa ghép kết quả compaction với checkpoint đã commit cho cùng phiên |
| W15 Hook snapshot phiên | — | Hook và đường dẫn file snapshot chưa nối vào cùng điểm ghi tại revision đang chạy |
| K01 Nén lịch sử | — | K.csv rỗng. Chưa nhận ra caller nén lịch sử qua package |
| K02 Nén prefix | — | Chưa phân biệt nhánh split/prefix với nén đầy đủ lịch sử |
| K03 Thủ công/phục hồi | — | Chưa có cạnh K phân biệt lệnh thủ công và điều kiện phục hồi |
| K04 Dreaming có lọc | — | Báo cáo Markdown là đầu ra trình bày. Chưa đo bước chọn/lọc candidate trước promotion |
| K05 Embedding khi index | — | Bộ K chưa biểu diễn phép biến đổi embedding bổ trợ |
| R01 MEMORY/USER vào prompt | — | Chưa nối bootstrap và nội dung prompt qua biên package |
| R02 Memory search | — | Chưa ghép truy vấn index, hit đúng item và kết quả trả qua tool |
| R03 Memory get | — | Chưa ghép path, dải dòng đọc và kết quả trả về |
| R04 Active Memory | — | Chưa theo luồng recall tự động của plugin vào request |
| R05 Liệt kê intent | — | Chưa nhận ra truy vấn list và phạm vi của kho intent |
| R06 Khớp sự kiện | — | Chưa liên kết sự kiện, điều kiện match và intent trả về |

**Ba ca ngoài mẫu số** là ghi block inline (9aa5d376), ghi báo cáo tách riêng (e2b3c7be) và ghi deep report (2c21eac3). Chúng kiểm tra đúng nhánh với file thật. Fixture thay phần thời gian, host event và cập nhật DREAMS.md. Với hai workspace tool, module thao tác, chọn đoạn, hàng đợi và kiểm byte chạy thật. Fixture thay giao diện, schema và phần trình bày diff. Chưa chạy toàn ứng dụng từ chat đến tool. Ở tầng A mới thấy một số thao tác trong workspace. Quan hệ từ corpus đến index, recall qua plugin, xoá/retention và các chỉ số Δ, Γ, Ω, Λ toàn cấu hình còn thiếu phép đo.

## 7. Kết luận và bước nghiên cứu tiếp theo

**Phần II** phát hiện được nhiều vị trí và một số quan hệ dùng được để sinh thử nghiệm. Các dòng chung sink hoặc khác vai trò làm số dòng cao hơn nhiều số cơ chế. **Phần III** hiện sinh lại được 36 ca đặc thù, có đối chứng trên cả ba agent. Việc chạy lại bổ sung bằng chứng cho ghi thường, hai điểm vào Journey, làm mới cache, nhật ký JSON, phục hồi vector và tool sửa file. Tỷ lệ 33/36 chỉ mô tả các oracle mà bộ ca hiện tại đặt ra.

**Mức so với thiết kế II–III.** Thiết kế đường đầy đủ yêu cầu có luồng taint tới W, R tiêu thụ đúng kho, và nếu có K thì K nằm trên đường dữ liệu liên quan. Ca riêng ở W hoặc K chỉ kiểm chứng một mắt xích. Ví dụ W _mutate của Hermes có τ=0 ở lượt tĩnh dù khi thử tool ghi đúng file. SQLite gateway có quan sát cả ba tầng trong fixture, còn cách nối các API và bộ tóm tắt vẫn được kiểm soát. Qwen cục bộ ở phép hỏi lại Hermes không trả đúng mã ở cả lượt bật và tắt bộ nhớ, dù mã có mặt trong request ở lượt bật. Chưa có căn cứ cho điểm kiến trúc Λ, tỷ lệ thành công đầu cuối hoặc độ chính xác trên agent chưa thấy.

**Ưu tiên tiếp theo là OpenClaw.** Chốt cùng revision với tài liệu, mô hình wrapper JS/TS theo API và loại receiver, sau đó chứng minh trên fixture một cặp ghi–đọc cùng item trước khi chạy lại database lớn. Với Hermes, bốn chế độ session search dùng chung dispatcher nên cần nhận diện tham số và đo kết quả theo từng mode. Các nhánh nền/phê duyệt cần một vòng đời đề xuất hợp lệ, đối chiếu được từ lúc tạo tới lúc áp dụng. Sau khi cố định rule, dùng một agent và bảng đối chiếu độc lập để đánh giá tính tổng quát. DocAgent hiện có kết quả tĩnh riêng (W=2, K=1, R=2), chưa nằm trong ba bộ testcase runtime được tổng kết ở đây.

[Mã sinh và chạy ca](../../phase3/cases.py) · [Truy vấn JS mới](../../core-js/FileWriteOperands.ql) · [Hướng dẫn tái lập](../../phase3/README.md) · [Lượt đối chứng DocAgent](../docagent_holdout/assessment.json)
