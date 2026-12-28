# ViEn-DocFaith · Hướng dẫn tiếng Việt

Mục tiêu gần là đo OCR, KIE và VQA theo từng ngôn ngữ, nguồn, điều kiện ảnh và ngân sách tính toán. Mục tiêu dài hạn là xác định nguyên nhân sai qua các can thiệp có đối chứng. [Đặc tả v0.2](protocol.vi.md) ghi đầy đủ 39 nhóm chỉ số và quyết định sau phản biện.

1. Làm theo [hướng dẫn chạy thử](../README.md#quick-start). Dùng Python 3.11 trở lên và font hỗ trợ tiếng Việt.
2. Đọc [thẻ dữ liệu](../data/README.md) và [định dạng đầu vào](evaluation.md). Chỉ gửi ảnh và prompt cho model. Giữ đáp án trong bộ chấm.
3. Kiểm tra kết quả fixture. Oracle lấy nhãn chuẩn nên phải đúng cả bốn biến thể. Mô hình giả luôn trả 75 phải trượt biến thể T. Hai ngôn ngữ trong demo dùng chung một template nên không thể dùng để ước lượng độ tin cậy.
4. Khi chạy thật, lưu phiên bản model, processor, phần cứng, cấu hình sinh, ảnh sau resize, token và trạng thái của mọi yêu cầu. Không công bố bảng xếp hạng từ pilot.

## Kế hoạch dữ liệu

Bắt đầu với bảng giá và hóa đơn. Mở rộng sang hành chính, y tế, logistics, giáo dục và tài liệu thực địa sau khi xác minh quyền, chất lượng nhãn và chi phí. Phân biệt dữ liệu thật, tổng hợp, bản đã chỉnh sửa. Không coi tỷ lệ nguồn dự kiến là ràng buộc cho dữ liệu thật.

Bốn model dự kiến là Qwen3.5-0.8B, 2B, 4B và 9B. Mỗi model có 200 tài liệu × 5 yêu cầu, cộng 30 tài liệu × 5 yêu cầu × 2 prompt bổ sung. Tổng 5.200 yêu cầu chưa tính lượt đo profile và can thiệp. Đây là kế hoạch, chưa có kết quả chạy.

## Đọc kết quả

Trong report, groups chứa điểm và bộ đếm theo ngôn ngữ/task/biến thể. quads chứa chỉ số phản thực. samples giữ bộ đếm để so sánh ghép cặp. Giá trị null nghĩa là không có mẫu số hợp lệ. Điểm retrieval hay attention chỉ giúp chọn giả thuyết. Để quy kết component cần đối chứng, can thiệp và xác nhận trên tập độc lập.
