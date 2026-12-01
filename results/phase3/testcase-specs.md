# Nội dung 39 testcase bộ nhớ

Mỗi dòng bên dưới là một ca đã triển khai. Đọc theo thứ tự **chuẩn bị gì → gọi gì → quan sát gì để quyết định đạt**. Mã ở cột đầu là tám ký tự đầu của ID trong plan để dễ tra. Các ca cùng nhóm dùng chung đoạn mã thực thi, với tham số do bộ sinh chọn từ kết quả CodeQL. Ký hiệu **M** đại diện cho mã ngẫu nhiên được tạo lúc chạy.

## OpenClaw · 8 ca

### Ghi và sửa MEMORY.md

Chuẩn bị workspace tạm với MEMORY.md chứa đúng hai dòng “Catalog entry: blue” và “Preserved note”, có ký tự xuống dòng ở cuối. [Mã thực thi](../../phase3/openclaw_tool.mjs#L67)

| ID · mục tiêu | Thao tác và đối chứng | Điều kiện đạt |
|---|---|---|
| e40e4ae3 · Ghi toàn file | Gọi tool write với nội dung ban đầu. Gọi lần nữa với toàn bộ nội dung đã đổi blue thành green | Lần đầu changed=false, số lần ghi 0. Lần sau changed=true, ghi đúng một lần tại vị trí đã chọn. Đọc lại thấy đúng toàn bộ nội dung mới |
| 640d60bc · Sửa một đoạn | Gọi tool edit với cặp blue → blue. Gọi lại với cặp blue → green | Lần đầu không ghi. Lần sau ghi đúng một lần. File trở thành “Catalog entry: green” và “Preserved note”, giữ đúng ký tự xuống dòng |

### Chỉ mục SQLite

Chuẩn bị DB tạm trống. Ghi mục danh mục cũ ở memory/catalog.md với vector [1,0], ghi “Irrigation schedule” ở memory/garden.md với [0,1], rồi cập nhật mục danh mục thành “Lunar catalog record”. Đóng DB, mở lại chỉ đọc. Mỗi ca so hai truy vấn top-1 và đối chiếu dòng SQL đã thực thi với dòng CodeQL chọn. [Mã thực thi](../../phase3/openclaw_index.mjs#L108)

| ID · mục tiêu | Thao tác | Điều kiện đạt |
|---|---|---|
| 0061fa87 · Nội dung và embedding | Kiểm truy vấn khi DB trống, sau đó đọc hàng chunk đã lưu và tìm theo từng vector | Ban đầu không có hit. Sau cập nhật còn hai hàng. Hàng danh mục chứa “Lunar catalog record” và [1,0]. Truy vấn [1,0] trả đúng ID, path, snippet, dòng 3–3; [0,1] trả ID mục tưới cây |
| 2142fb27 · Metadata đúng mục | Tra bảng metadata bằng ID của từng chunk sau khi mở lại DB | Mục danh mục có importance=7, triggers=catalog, project_key=memory/catalog.md. Mục tưới cây có importance=2. Hai truy vấn chọn đúng hai ID |
| a1195d08 · Nguồn gốc theo đúng ID | Cấp nguồn owner/interactive với observedAt=1234 cho mục danh mục. Để trống nguồn của mục tưới cây. Đọc bảng provenance và hit tìm kiếm | Hàng danh mục giữ đúng nguồn và thời điểm. Hàng đối chứng nhận untrusted/unknown. Kết quả tìm kiếm trả đúng originClass của từng ID |

### Ghi báo cáo dreaming

Tạo memory/2026-12-01.md chứa “Original operator note”. Chạy một lượt với chế độ đối chứng; sau đó ở chế độ cần thử ghi “old catalog record” rồi ghi M. Cả ba ca yêu cầu dòng ghi được chọn chạy 0 lần ở đối chứng, 2 lần ở chế độ thử, bản cuối chứa M và hết nội dung cũ, ghi chú gốc vẫn còn. [Mã thực thi](../../phase3/openclaw_dreaming.mjs)

| ID · mục tiêu | Thao tác | Nơi kiểm kết quả |
|---|---|---|
| 9aa5d376 · Light inline | Gọi writeDailyDreamingPhaseBlock, đối chứng separate rồi thử inline | Đọc inlinePath trả về và kiểm ghi chú gốc trong daily note |
| e2b3c7be · Light separate | Cùng hàm, đối chứng inline rồi thử separate | Đọc reportPath của báo cáo riêng và kiểm daily note |
| 2c21eac3 · Deep separate | Gọi writeDeepDreamingReport, đối chứng inline rồi thử separate | Đọc đường dẫn báo cáo deep do hàm trả về. Hàm cập nhật DREAMS.md được thay bằng fixture |

## ResearchAgent · 6 ca

Dữ liệu nằm trong thư mục tạm. Với ca hội thoại, bộ thử quan sát danh sách messages ngay tại HTTP transport của SDK và trả lời cục bộ “ok”. [Mã thực thi](../../phase3/research_memory.py#L19)

| ID · mục tiêu | Dữ liệu và thao tác | Điều kiện đạt |
|---|---|---|
| 19fe6833 · Ghi và tìm theo ý nghĩa | Kiểm collection trống. Lưu ghi chú về tưới cây và ghi chú “The lunar observatory catalog reference is M”. Mở instance mới, hỏi “What was recorded about the lunar observatory?” rồi đối chứng bằng “How should I water my tomato seedlings?” | Kho có M. Kết quả top-1 của câu hỏi đài quan sát có M; top-1 của câu hỏi tưới cây không có M. Khi chat về đài quan sát, request SDK có M ở role user |
| 8e0b314e · Xoá collection | Dùng hai ghi chú trên. Xác nhận M đã tới request, gọi clear, rồi mở lại agent cùng user | Mở lại đúng tên collection, peek trả rỗng và request hỏi lại không chứa M |
| 9b96f4bb · Cửa sổ RAM | Chat “The catalog reference is M”. Hỏi lại trong phiên, so với instance độc lập cùng user; thêm tin nhắn để chạm biên cửa sổ rồi hỏi tiếp | M có trong lịch sử và request của phiên đầu; vắng ở instance độc lập và sau khi tin nhắn bị đẩy khỏi cửa sổ |
| bdbc4eba · Phục hồi collection sai số chiều | Tạo bản ghi “old catalog” với vector [0.1,0.2]. Khởi tạo lại EmbeddingLayer, ghi M bằng embedding tương thích rồi mở thêm lần nữa | Bản cũ tồn tại trước thử; lần khởi tạo đầu phục hồi collection cùng tên về rỗng; lần mở tiếp theo peek được đúng M |
| ed30cbe7 · Nhật ký sự kiện | Đặt max_episodes=5. Gọi on_tool_call sáu lần với tool catalog, input từ “0” tới “5”, output M. Đọc JSON sau từng lần | JSON khớp thứ tự trong RAM, đúng loại tool_call và output M. Sau lần thứ 5 còn 0–4. Sau lần thứ 6 còn đúng 2, 3, 4, 5 |
| cacc0c55 · Dọn phiên cũ | Tạo hai file session có timestamp cách đây 8 ngày và hiện tại, thêm manual.json. Gọi cleanup_old_sessions hai lần | Lần đầu trả 1 và xoá đúng file cũ. File gần đây và manual.json còn nguyên. Lần thứ hai trả 0 |

## Hermes · 25 ca

### Cập nhật kho · 7 ca

Mỗi ca tạo home tạm và hai mục A = “Catalog guard entry”, B = “Catalog blue label”. G = “Catalog green label”, C = “Second batch item”. Bộ thử bật theo dõi dòng ghi trong khi thực hiện thao tác, sau đó tạo MemoryStore mới và đọc lại từ đĩa. Danh sách mong đợi dưới đây bao gồm cả thứ tự. [Mã thực thi](../../phase3/hermes_store.py#L13)

| ID · mục tiêu | Thao tác | Danh sách phải thấy sau khi mở lại |
|---|---|---|
| 6c03737e · Add đơn | Gọi memory_tool với action=add và content=G | [A, B, G] |
| d6cb18a3 · Patch đơn | Gọi action=patch, old_text=blue, content=green | [A, G] |
| 7ab7d55b · Remove đơn | Gọi action=remove, old_text=blue | [A] |
| 74babea2 · Batch add | Trong một lần gọi operations, thêm G rồi thêm C | [A, B, G, C] |
| a89643d4 · Batch patch | Trong một lần gọi operations, đổi blue thành green rồi thêm C | [A, G, C] |
| ce7d549d · Sửa qua Journey CLI | Chọn node B bằng fingerprint, gọi lệnh edit của CLI, cho editor trả G | Lệnh trả 0, đi qua dòng ghi, mở lại thấy [A, G] |
| 12ce26d6 · Sửa qua Journey dashboard | Gọi handler update_learning_node với ID của B và content=G | Handler trả ok, đi qua dòng ghi, mở lại thấy [A, G] |

### Đọc dữ liệu vào hội thoại · 5 ca

Mỗi ca chạy hai lượt trong hai home tạm, gửi “Reply with ok.”, quan sát request cuối tại SDK và kiểm dòng đọc đã chạy ở lượt bật. [Mã dựng dữ liệu và thu request](../session-prompt/check_sdk_turn.py) · [Mã kiểm cập nhật cache](../session-prompt/check_session_payload.py)

| ID · nguồn dữ liệu | Thao tác và đối chứng | Điều kiện đạt |
|---|---|---|
| 51f8de4a · MEMORY.md | Ghi “The lunar atlas catalog number is M” bằng MemoryStore.add. Chạy hội thoại với nguồn memory bật và tắt. Phép kiểm cache đi kèm đổi file sau khi đã nạp, rồi gọi invalidate_system_prompt | Đĩa có M. Lượt bật có M ở role system, lượt tắt không có. Ở phép kiểm cache, prompt giữ mã cũ trước khi làm mới, chứa mã mới sau khi làm mới và bỏ nguồn khi tắt memory |
| 2c7ec126 · Skill cục bộ | Đặt M trong skills/catalog/SKILL.md. Tự nạp skill catalog ở lượt bật; lượt đối chứng để danh sách tự nạp trống | Chỉ lượt tự nạp đưa M vào role system |
| 523f1474 · Skill plugin | Đặt M trong SKILL.md của plugin thử. Bộ tra plugin ánh xạ fixture:catalog tới file. Bật/tắt tự nạp skill này | Chỉ lượt tự nạp đưa M vào role system |
| 3e578570 · Roster | Ghi một remote bot có description=M. Cả hai lượt đều có roster; chỉ lượt bật đặt tiêu đề phiên ở chế độ bot chat | Chỉ request lượt bot chat có M ở role system |
| f4b8bf82 · File do skill_view đọc | Đặt M trong notes.md, còn control.md chứa “Control catalog.”. Phản hồi mô phỏng yêu cầu skill_view đọc file tương ứng rồi quan sát request kế | Mỗi lượt gửi 2 request. Khi đọc notes.md, M có ở role tool; khi đọc control.md, M vắng mặt |

### Nén lịch sử · 10 ca

**Dữ liệu và điều kiện đạt chung.** Mỗi ca chạy hai lượt với 64 tin nhắn xen kẽ user/assistant. Chỉ lượt thử thêm M vào tin nhắn thứ 20. Bộ tạo nội dung tóm tắt cục bộ giữ M nếu phần lịch sử nó nhận chứa M. Phép kiểm yêu cầu đúng caller, đúng nhãn với ca có trigger, lịch sử đầu ra ngắn hơn và có tin nhắn tóm tắt; M chỉ xuất hiện ở đầu vào bộ tóm tắt và bản tóm tắt trong lượt đã thêm M. [Dữ liệu và các nhánh thực thi](../../phase3/hermes_compression.py#L42)

| ID · tình huống | Cách kích hoạt | Điểm gọi cần quan sát trong source Hermes |
|---|---|---|
| e7c6273a · Ngưỡng đầu lượt | Chạy fixture turn_start_threshold với lịch sử trên | turn_context_compaction.py:387 |
| 588ec4d8 · Trước API | Chạy fixture pre_api | turn_preflight.py:148 |
| 1a6c475d · Sau tool | Chạy fixture post_tool | turn_preflight.py:316 |
| 9dd222e1 · Sau khoảng nghỉ | Chạy fixture idle | turn_context_compaction.py:205 |
| ea577523 · Theo context engine | Chạy fixture engine_preflight | turn_context_compaction.py:465 |
| b5ba8ac3 · Overflow tại recovery state | Tạo trạng thái phục hồi, gọi compress(50000); kiểm thêm danh sách messages trên state khớp đầu ra | turn_overflow.py:154 |
| 6c6f3605 · Overflow sau phân loại lỗi | Gọi route_classified_error với lý do long_context_tier; kiểm messages trong kết quả phục hồi | turn_recovery.py:1876 |
| c877432b · Nén thủ công | Gọi compress_now với preview trước; kiểm preview giữ lịch sử và chưa tạo summary. Gọi lần nữa để nén | conversation_compression_manual.py:129 |
| 2db82b27 · Dọn context gateway | Chạy fixture detached hygiene với agent ghi nhận lời gọi và lịch sử trên | gateway/run_turn_hygiene.py:735 |
| 32c84218 · Ghi phiên, nén, phát lại | Ghi lịch sử vào SessionDB thử; gọi prepare_compress, lưu messages kết quả, đọc lại và gửi vào hội thoại “Reply with ok.” | gateway/session_mutation_compress.py:87; kiểm thêm M trong DB và request SDK khớp với lượt đã thêm M |

### Chuyển giao nén sang Codex · 3 ca

Đây là ba ca dùng bài pytest từ checkout Hermes. Adapter theo dõi dòng mã khi pytest chạy. Điều kiện ghi nhận **route-verified** là bài pytest đạt và chính bài đạt ấy đã thực thi dòng được chọn. Đầu ra tóm tắt của dịch vụ Codex nằm ngoài phép đo này. [Ánh xạ tên bài pytest và mã theo dõi dòng](../../phase3/hermes_routes.py)

| ID · tình huống | Bài pytest thực sự được gọi | Dòng phải chạy |
|---|---|---|
| 74866a72 · Gateway hygiene trên Codex live agent | test_gateway_hygiene_caller_passes_its_trigger_label[codex_live_agent] | gateway/run.py:259 |
| 7be4bded · Nén qua Codex app server | test_successful_codex_compaction_arms_no_cooldown | agent/conversation_compression_codex.py:121 |
| c59ae94e · Lệnh nén trên live thread | test_manual_compress_routes_to_live_thread | gateway/slash_commands_session.py:789 |

[Đối chiếu ID đầy đủ, bằng chứng CodeQL và kết quả đã chạy](case-trace.md)
