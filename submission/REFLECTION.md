### Ô 1 — Một quyết định kỹ thuật đã đổi sau phép kiểm

Khi chạy phép kiểm `tests/test_cp2_gates.py` (cụ thể các ca `test_replay_keeps_one_row` và `test_conflict_quarantines_whole_group`), hàm `deduplicate` trong `starter/gates.py` phát sinh lỗi `TypeError: 'int' object is not iterable` do giả định nhầm `group_by_key(events)` trả về danh sách cặp `(key, group)` trong khi thực tế trả về `dict` có khóa `(order_id, source_seq)`. Sau khi đối chiếu lại định nghĩa trong `lib/silver_rules.py`, vòng lặp đã được sửa thành `for _, group in sorted(group_by_key(events).items()):` để duyệt đúng danh sách `Event` theo thứ tự khóa xác định, giúp toàn bộ ca kiểm thử replay và cách ly xung đột vượt qua.

### Ô 2 — Một giới hạn còn lại và tình huống ảnh hưởng đến kết quả

Bộ phát hiện PII trong `starter/governance.py` (`detect_pii` và `find_pii_spans`) chỉ dựa trên biểu thức chính quy cố định và bảng mã tỉnh `PROVINCE_CODES`. Trong thực tế, nếu trường văn bản tự do như `delivery_note` chứa họ tên cá nhân hoặc số điện thoại/CCCD viết sai quy chuẩn (ví dụ chèn ký tự lạ, thiếu chữ số hoặc viết bằng chữ), detector sẽ bỏ sót và làm lọt thông tin định danh ra tầng phục vụ; giới hạn này hiện mới được bù đắp một phần ở tầng schema nhờ nhãn phân loại ODCS (`restricted`/`internal`) và cơ chế chiếu/che cột tĩnh trên view `serving.orders_agent`.

### Ô 3 — Mức dùng AI theo RULES.md

- **Công cụ:** Trợ lý AI trong IDE
- **Phần đã dùng:** Giải thích yêu cầu từng mốc CP1–CP6, tra cứu schema/đặc tả, gợi ý hướng gỡ lỗi ở CP2, hỗ trợ khung mã nguồn và đối chiếu số liệu từ `results/` khi viết báo cáo; toàn bộ mã nộp và nội dung báo cáo cuối cùng do người làm trực tiếp rà soát và hoàn thiện.
- **Cách tự kiểm:** Chạy xác minh độc lập trên máy cá nhân bằng `run.py check CP1` đến `CP5`, `run.py all`, `evaluate.py` (đạt 85/85 điểm D), `run.py submit-check` và `python -m labkit`.