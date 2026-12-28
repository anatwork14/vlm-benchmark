# ViEn-DocFaith v0.2 | Quyết định thiết kế và quy trình thực nghiệm

28/12/2026 · Phạm vi là VLM xử lý tài liệu VI–EN. Đây là thiết kế pilot, chưa có xếp hạng thực nghiệm. Các ngưỡng và phân bổ dưới đây là đề xuất nội bộ.

**Quyết định sau phản biện.** Giữ mục tiêu so sánh và chẩn đoán. Đưa sáu sửa đổi vào đặc tả với các điều kiện ở mục 7–9. Các phép dò kiến trúc là thăm dò. Không dùng mức 85% như chỉ số sẵn sàng. Chưa chạy inference. Các ký hiệu pha trong tài liệu này áp dụng cho benchmark.

## 1. Hai bảng kết quả và một tập chẩn đoán

1. **Chất lượng theo task.** Một hàng cho mỗi model × revision × cấu hình × dataset × ngôn ngữ × task. Xuất số tài liệu gốc, số truy vấn, tỷ lệ hoàn thành, điểm, khoảng tin cậy, chênh lệch từng cặp và số ca hai bên thắng. OCR dùng CER trên văn bản cùng cấp. KIE dùng micro-F1 thực thể khớp chính xác và Doc-EM. VQA dùng scorer chính thức trên từng nguồn, EM cho câu trả lời ngắn có đáp án xác định. Với grounded VQA, báo riêng điểm đáp án và điểm kết hợp. Không cộng các thang điểm khác nhau.
2. **Tốc độ và chi phí.** Giữ các khóa trên và thêm phần cứng, backend, precision, batch, concurrency, kích thước ảnh thực sau resize, số patch trước merge, token ảnh sau merge nếu xác định được, token prompt và output, chế độ thinking, cache, TTFT, E2E, TPOT, VRAM. Chỉ kết luận Pareto trong cùng workload. A trội khi chất lượng không thấp hơn, thời gian và bộ nhớ không cao hơn, ít nhất một chiều tốt hơn. Đánh dấu bất định nếu khoảng sai số cho phép đảo thứ tự.
3. **Chẩn đoán.** Cùng một tài liệu, một ô đích, một ô nhiễu. Gán nhãn transcript, ô, hàng, cột, giá trị, câu hỏi, đáp án, bằng chứng và phép biến đổi được phép. Dùng cùng ảnh để hỏi OCR, KIE và VQA độc lập. Tách mẫu dùng phát triển khỏi tập xác nhận theo tài liệu gốc và họ template.

## 2. Dữ liệu và thứ tự chạy

- P0. Dựng 15 fixture nhỏ kiểm tra scorer, bao gồm các tình huống ở mục 6. Kiểm tra con số bằng tay trước khi chạy model.
- P1. Chỉ hiệu chỉnh và thăm dò, không công bố thứ hạng xác nhận. Thí điểm 100 tài liệu gốc mỗi ngôn ngữ trong miền hóa đơn hoặc bảng tài chính, cùng schema và độ khó tương ứng. Nếu đủ nhãn, mỗi tài liệu có 1 OCR, 1 KIE, 3 VQA, tổng 1.000 yêu cầu/model trước biến thể. Đếm riêng số ảnh render, tài liệu, câu hỏi, cặp và request. Tạo cặp VI–EN từ cùng mẫu thì gom cả hai vào một cụm khi ước lượng. Báo riêng dữ liệu thật, tổng hợp và dữ liệu đã chỉnh sửa. Không ép các tỷ lệ 55/30/15 hay null 25% lên tập thật.
- P2. Chạy đối chứng trên tập chẩn đoán định trước gồm cả ca đúng và sai. Nếu chọn riêng lỗi sau khi xem kết quả, gắn nhãn thăm dò. Xác nhận giả thuyết trên tài liệu mới. Chỉ mở rộng sáu domain sau khi ước lượng được chi phí, độ bất định và độ tin cậy nhãn.
- P3. Xếp hạng xác nhận trên tập độc lập sau khi khóa cỡ mẫu, họ giả thuyết, tiêu chí thực dụng, prompt, model và scorer. Không tái sử dụng dữ liệu chọn giả thuyết ở P1–P2 để xác nhận.
- Nguồn ứng viên đã đối chiếu một phần với tài liệu gốc bên dưới. Không nguồn nào mặc nhiên đủ cả ba tác vụ. Những nguồn khác trong đề xuất giữ trạng thái chưa thẩm định. Không suy ra một bộ dữ liệu không tồn tại từ việc chưa tìm thấy.
  - [VietFinTab](https://huggingface.co/datasets/VietFinTabGroup/VietFinTab) có 10.383 bảng, chỉ 1.000 có JSON nội dung và hộp ô. Kiểm tra quyền đối với báo cáo gốc. [MC-OCR](https://github.com/ndcuong91/MC_OCR) có báo cáo lỗi nhãn từ đội dự thi. Kiểm tra từng mẫu được chọn, chia theo cửa hàng và template.
  - [ViInfographicVQA](https://github.com/duongtruongbinh/ViInfographicVQA) có 20.409 QA. [MMDocBench](https://huggingface.co/datasets/next-tat/MMDocBench) có 4.338 QA và 11.353 vùng. Dùng làm đánh giá bổ sung, không đối chiếu chênh lệch hai nguồn như hiệu ứng ngôn ngữ.
  - [CORD](https://github.com/clovaai/cord) là hóa đơn Indonesia. [VietHTR-Line](https://huggingface.co/datasets/5CD-AI/VietHTR-Line) cần quyền truy cập, dùng riêng cho chữ viết tay. [ReceiptBench](https://github.com/wwwT0ri/ReceiptBench) là ứng viên sau khi xác nhận quyền ảnh, nhãn và ngôn ngữ từng mẫu.
- Manifest bắt buộc có source/revision/split, doc_id, cluster_id, template_id, language, task, parent_id, variant, GT_version, evidence, nguồn nhãn, quyền sử dụng và trạng thái kiểm duyệt. Soát trùng ảnh, OCR và template giữa các tập. Không biết dữ liệu pretraining thì ghi unknown. Đối chiếu ảnh render với GT sau cắt, xuống dòng, làm tròn, thay font. Hai người chấm độc lập rồi phân xử. Dùng CER giữa transcript, F1 trường, IoU vùng và kappa cho nhãn phân loại.

## 3. Đối chiếu toàn bộ 39 nhóm trong đề xuất

Mỗi dòng là một nhóm. Một nhóm có thể phát sinh nhiều cột. Mọi tỷ lệ phải kèm tử, mẫu và số bị loại. Mẫu số bằng 0 trả NA.

| ID | Quyết định | Quy tắc |
|---|---|---|
| A1 | Chính | CER = tổng edit ký tự / tổng ký tự GT sau NFC, giữ dấu. Có thể vượt 1. WER tiếng Việt cần công bố tách âm tiết hay từ. |
| A2 | Sửa tên | NED = edit/max độ dài, càng thấp càng tốt. NES = 1−NED. Hai chuỗi rỗng có NED 0. |
| A3 | Tách | DER_vowel giữ mẫu số nguyên âm v0.1. Thêm DER_tone, DER_quality, DER_d_bar và DER_all theo mục 7. |
| A4 | Phụ | BCER quy định riêng đ/Đ sang d/D. Không suy ra tokenizer gây lỗi. |
| A5 | Có điều kiện | Đóng băng corpus, cách tách từ và ngưỡng hiếm trước test. Hiếm khác OOV. |
| A6 | Phụ | Tách khớp chuỗi gốc khỏi khớp giá trị Decimal sau parse theo locale. Mã giữ số 0 đầu. |
| A7 | Phụ | Chấm tại vị trí lỗi cố ý đã gán nhãn, không tìm chuỗi trên toàn trang. |
| A8 | Sửa | Token dư theo multiset gồm cả thay thế. Báo insertion theo alignment và false text trên ảnh trống riêng. |
| A9 | Tách | Báo hit-cap, truncation và lặp bất thường riêng, kiểm tra đoạn lặp có trong GT. |
| A10 | Có điều kiện | Ghép block trước, báo coverage và quy tắc cho nhiều thứ tự đọc đúng. |
| A11 | Có điều kiện | Dùng scorer TEDS/TEDS-S gốc, cố định chuẩn HTML, chi phí sửa ô và rowspan. |
| A12 | Có điều kiện | Dùng [OmniDocBench](https://github.com/opendatalab/OmniDocBench) đúng phiên bản và thang điểm. Không dùng Overall cho OCR thuần. |
| B1 | Chính | Header theo doc và field. Ghép dòng B10 trước khi đếm từng thực thể. F1 = 2TP/(2TP+FP+FN). Giá trị sai tạo FP và FN. Macro theo loại trường có support. |
| B2 | Chính | Doc-EM yêu cầu đủ schema và không thừa. Field-EM báo riêng present và null. |
| B3 | Phụ | ANLS* khóa phiên bản, kiểu dữ liệu và quy tắc list. |
| B4 | Sửa | Nếu đo similarity thì ghi 1−normalized distance. Cố định thứ tự key và chi phí node. |
| B5 | Tách | Parse thành công khác schema hợp lệ. Từ chối duplicate key, không sửa JSON ngầm. |
| B6 | Sửa | F1 trên JSON hợp lệ đi kèm tỷ lệ hợp lệ. So sánh phụ trên giao tập hợp lệ. Không cô lập binding. |
| B7 | Sửa | Trùng giá trị trường khác chỉ là dấu hiệu. Báo cả tỷ lệ trên toàn bộ trường có mặt và tỷ trọng trong lỗi khác rỗng theo mục 7. |
| B8 | Có điều kiện | Chỉ chấm nguồn khi có cell ID, tọa độ hoặc edit phân biệt nguồn. Giá trị bằng nhau không xác định ô. |
| B9 | Sửa | FFHR = số trường xác nhận vắng nhưng điền cụ thể / số trường xác nhận vắng. Báo riêng missing, invalid và unknown. |
| B10 | Có điều kiện | Ghép Hungarian một lần cho mỗi bảng theo mục 7. Báo precision, recall và F1 ở cấp dòng riêng với điểm cấp trường B1. |
| B11 | Tách | Chỉ kiểm tra phương trình đúng với schema và chính sách thuế. Báo tỷ lệ đủ toán hạng. Đo IoU riêng. |
| C1 | Chính khi phù hợp | EM sau chuẩn hóa khóa trước. Token F1 theo multiset và quy tắc ngôn ngữ. |
| C2 | Theo nguồn | ANLS lấy max similarity qua đáp án hợp lệ nếu NED < 0,5, còn lại 0. Dùng scorer nguồn cho biên và kiểu phức tạp. |
| C3 | Theo nguồn | Tiền trích xuất chính xác theo đơn vị nhỏ nhất. Với biểu đồ dùng dung sai nguồn và quy tắc riêng khi GT bằng 0. |
| C4 | Có điều kiện | Nhiều vùng dùng IoU trên hợp mask cùng hệ tọa độ, phân biệt trang. Nếu cần đủ từng ô, thêm F1 ghép hộp một-một. |
| C5 | Phụ | Tách điểm tọa độ do model xuất khỏi cực đại attention. |
| C6 | Sửa | Recall@k = số trang đúng trong top k / số trang GT. Đủ toàn bộ là AllHit@k. |
| C7 | Chính khi có vùng | Joint = trung bình chỉ báo đáp án đúng và IoU ≥ 0,5. Thiếu vùng dự đoán tính sai. Đây là định vị quan sát được. |
| C8 | Nội bộ | PairAcc yêu cầu đúng cả gốc và edit. Không mặc định tương đương scorer HallusionBench. |
| C9 | Sửa | Báo đúng sau đổi đích có điều kiện gốc đúng, giữ nguyên khi đổi nhiễu, và độ ổn định khi vẽ lại. |
| C10 | Chính khi có nhãn | Unans-F1, tỷ lệ trả lời cụ thể trên câu thiếu dữ kiện và từ chối trên câu đủ dữ kiện. Tách timeout. |
| C11 | Tách | Không cộng hai tỷ lệ khác mẫu số. Chỉ chấm unsupported claim khi có quy trình kiểm chứng từng mệnh đề. |
| C12 | Có điều kiện | Đánh giá thực thi chương trình tương đương trên GT, không suy diễn quá trình suy nghĩ nội bộ. |
| D1 | Có điều kiện | ECE = tổng theo bin của tỷ trọng bin × độ lệch tuyệt đối accuracy và confidence. Khóa cách tạo confidence và bin, hiệu chỉnh trên dev. |
| D2 | Có điều kiện | AURC = trung bình tỷ lệ lỗi trong top k với k từ 1 tới N theo confidence giảm dần. Khóa xử lý hòa. |
| D3 | Sửa | Cùng tài liệu, dùng clean−degraded với điểm cao tốt và degraded−clean với CER. |
| D4 | Bắt buộc | Đo E2E và TTFT riêng. Token ảnh là biến giải thích chi phí, không tự xác định hiệu suất. |

## 4. Từ hiện tượng đến kiểm chứng component

Ví dụ A có giá 75, B cũng có giá 75. Hỏi giá A. Tạo bốn phiên bản có cùng font, vị trí, độ dài giá trị và ngữ cảnh. Gốc O có đáp án 75, vẽ lại S vẫn 75, thay A thành 82 ở T, thay B thành 93 ở R. Trong nhánh trường độc lập, loại trường hợp edit làm thay đổi ngữ nghĩa khác hoặc mâu thuẫn với tổng tiền. Dùng giá trị mới duy nhất. Đổi cân bằng các giá trị qua nhiều mẫu. Nếu cần, lặp lại với giá trị mới độc lập trên tập xác nhận.

- SelectiveAcc = mean(correct O × correct S × correct T × correct R). Báo thêm từng điều kiện và số ca gốc đúng. Một model luôn trả 75 trượt T.
- RivalFollow = mean(ŷR = 93 | O đúng) trong ví dụ. So với tỷ lệ trả chính giá trị mới đó ở S. Không chọn rival dựa trên phản ứng rồi đo lại cùng dữ liệu.
- Đo đồng thời OCR ô trên toàn trang, OCR crop, KIE, VQA trực tiếp và VQA suy luận. Báo P(KIE sai | OCR toàn trang tại ô đúng) và P(VQA sai | mọi toán hạng được trích đúng). Đây là quan hệ hành vi giữa các lần gọi.
- Can thiệp từ ngoài vào trong. Thay độ phân giải, so crop với ảnh che nhiễu giữ mật độ pixel, cung cấp transcript chuẩn có/không có tọa độ, rồi cung cấp toán hạng chuẩn. Đối chứng prompt có độ dài tương tự. Mỗi thay đổi có thể tác động nhiều khối.
- Với model mở, xác minh đường truyền thực tế và các nhánh phụ. Lưu activation có chọn lọc tại encoder trước merge, sau merger/projector và các tầng decoder. Trên cặp sạch và suy giảm giữ nguyên đáp án và lưới token, thay activation vùng đích của bản suy giảm bằng bản sạch trong cùng checkpoint. So với thay vùng ngoài đích cùng kích thước, chạy no-op, kiểm tra patch ngược. Không ghép tensor giữa model khác nhau.
- Với điểm cao tốt S, hiệu ứng ròng tại l là trung bình S(patch đích) − S(patch đối chứng) trên cùng mẫu. Báo thêm chênh lệch so với suy giảm gốc, số ca sửa đúng và làm hỏng, CI theo cụm. Chấm cả sinh tự do và riêng log P(đáp án đúng) − log P(đáp án nhiễu) dưới cùng prefix, ưu tiên cặp cùng số token. Tác động tại l chứng minh khả năng thay đổi đầu ra theo can thiệp đó. Để quy lỗi cho phép biến đổi của một khối, giữ đầu vào khối cố định, thay riêng phép biến đổi bằng phương án tương thích, so với đối chứng cùng chi phí rồi tái kiểm tra trên holdout. Không cộng hiệu ứng các tầng thành 100%.
- API kín chỉ báo hành vi và thời gian quan sát được. Không suy ra vị trí lỗi nội bộ. Tham khảo [activation patching](https://arxiv.org/abs/2309.16042).

### 4.1. Nhánh xung đột số học riêng

Ví dụ số lượng 2, đơn giá in 75 và thành tiền 150. Tạo thiết kế 2 × 2 với đơn giá in 75 hoặc 82 và thành tiền 150 hoặc 164. Cân bằng cả hai hướng, cùng kiểu chữ, cùng số chữ số, không cho thêm ô lặp lại đáp án. Hai tổ hợp nhất quán làm đối chứng. Hai tổ hợp xung đột chỉ dùng trong chẩn đoán, không gộp vào SelectiveAcc hay xếp hạng tài liệu thật. Dùng dữ liệu dựng hoặc bản được phép sửa.

Hỏi tách biệt “Chép nguyên đơn giá in trên dòng” và “Tính đơn giá từ thành tiền và số lượng”. Với câu chép ở tập xung đột, báo tỷ lệ khớp giá in, khớp giá suy ra, đáp án khác, từ chối và lỗi hệ thống trên cùng mẫu số. Với câu tính dùng giá suy ra làm GT. Báo chênh lệch độ chính xác chép giữa hai điều kiện khi giữ nguyên giá in. Khớp giá suy ra chưa chứng minh model đã thực hiện phép chia. Với nhánh độc lập, kiểm tra mọi đường suy ngược như tổng, ô lặp hoặc mã có quy luật.

## 5. So sánh công bằng và thời gian

Mỗi model chạy cấu hình bản địa với cùng yêu cầu đầu ra, chat template đúng model. Chạy thêm cấu hình cùng ngân sách pixel và phần cứng nếu khả thi. Ghi phiên bản, giới hạn output, sampling và stop. Giữ prompt và parser cố định trong từng task. Báo riêng lỗi hệ thống, hết token và sai nội dung. Với tỷ lệ thành công đầu cuối, request thất bại tính sai. Với CER và entity F1, công bố thêm kết quả quy ước đầu ra rỗng cho lỗi, số lỗi và điểm trên giao tập hoàn thành. Không cho null đúng nhờ request lỗi.

- Batch 1, concurrency 1 cho latency. Tách cold start. Khởi động nóng 10 lần rồi đo 3 lượt xen kẽ thứ tự model, tăng nếu chưa ổn định. Đo throughput riêng dưới tải cố định. Báo p50, p95 theo task và nhóm độ dài đầu ra. Gộp lượt lặp theo tài liệu khi suy luận thống kê.
- Từ lúc nhận input t0, token đầu t1, token cuối tn và trả kết quả hoàn chỉnh te. TTFT = t1−t0, TPOT = (tn−t1)/(n−1) nếu n>1, E2E = te−t0. Ghi rõ token nội bộ hay hiển thị. Không có stream hoặc timestamp thì ghi NA. Throughput = tổng request hoàn thành / thời gian cửa sổ. Tham khảo [NVIDIA GenAI-Perf](https://docs.nvidia.com/deeplearning/triton-inference-server/user-guide/docs/perf_analyzer/genai-perf/README.html).
- Tách lượt profile khỏi lượt đo tốc độ. Dùng đồng hồ monotonic cho toàn trình, GPU events trên đúng stream và đồng bộ trước đọc. Ghi CPU preprocess, truyền dữ liệu, vision, merge, prefill ngôn ngữ, decode, parse. Tránh tính lặp vision bên trong prefill. Khi có overlap dùng timeline. Không cộng p95 các khối. So đầu ra bật/tắt hook. Đo peak allocated và reserved riêng.

## 6. Khóa tiêu chí kết luận

- [Wilson](https://itl.nist.gov/div898/handbook/prc/section2/prc241.htm) cho tỷ lệ nhị phân độc lập có nửa độ rộng h = 1,96 × sqrt[p(1−p)/n + 1,96²/(4n²)] / (1+1,96²/n). Với p dự kiến 0,8 cần khoảng 501 đơn vị cho h ≤ 0,035. Không áp dụng cho CER hay F1.
- Với biến đúng/sai ghép cặp, đặt q = tỷ lệ bất đồng và d = chênh lệch kỳ vọng. Ước lượng sơ bộ n ≈ (1,96+0,84)²q/d² cho alpha hai phía 5% và power 80%, trước điều chỉnh nhiều so sánh. q=0,20 và d=0,05 cho khoảng 628 cặp độc lập. Dùng mô phỏng theo cụm sau pilot cho thiết kế thật.
- Bootstrap 10.000 lần, lấy lại cụm độc lập trong từng tầng, cùng chỉ số cho mọi model, giữ cả QA và biến thể, tính lại toàn bộ CER và F1 mỗi lần. Đặt Δ dương khi A tốt hơn. Chốt biên thực dụng ε theo chi phí lỗi trước test. Với K so sánh xác nhận, dùng CI đồng thời Bonferroni mức 1−0,05/K từng cặp, tăng số lần lấy mẫu nếu đuôi quá ít. A thắng khi cận dưới > ε, B thắng khi cận trên < −ε, tương đương thực dụng khi cả CI nằm trong [−ε,ε], còn lại chưa phân định.
- 12 ca đầu và kết quả mong đợi: NFC tương đương → CER 0. Thêm dấu sai → DER tăng. Chèn ký tự đầu → không lệch toàn bộ dấu. GT trống → CER riêng NA. 001 khác 1 với mã. JSON trùng key → invalid. Thiếu key khác null. Sai giá trị → FP và FN. Hai ô bằng nhau → nguồn chưa xác định. NED 0,5 → ANLS 0 theo luật C2. Đúng đáp án thiếu bbox → Joint 0. Một token → TPOT NA.
- Đầu ra pilot gồm manifest, phiên bản scorer, dự đoán thô đã xử lý thông tin nhạy cảm, bảng từng mẫu, bảng hiệu số ghép cặp, hồ sơ thời gian và danh mục ca lỗi có bằng chứng. Chỉ đề xuất sửa kiến trúc khi có hiệu ứng lặp lại, kiểm soát chi phí và đánh giá trên tập độc lập.

## 7. Hợp đồng chấm điểm sau phản biện

### 7.1. Dấu tiếng Việt

NFC, phân đoạn grapheme theo [Unicode UAX #29](https://unicode.org/reports/tr29/), cố định phiên bản Unicode. Căn chỉnh toàn chuỗi với chi phí insert, delete, substitute bằng 1 và match bằng 0. Trong các đường tối ưu, tối đa số cặp cùng gốc, sau đó tối đa cặp khớp hoàn toàn. Nếu vẫn hòa, truy ngược từ cuối, ưu tiên chéo, xóa, chèn. Để nhận diện gốc, dùng NFD bỏ dấu tiếng Việt, ánh xạ đ/Đ sang d/D tường minh. Chỉ bỏ phân biệt hoa thường khi phân loại dấu. CER vẫn chấm theo quy ước task.

- V là cặp cùng gốc a/e/i/o/u/y. D là cặp cùng gốc d, gồm cả đ. Không lọc bỏ GT không dấu vì cần đo dấu bị thêm.
- DER_tone = số cặp V khác thanh / |V|. DER_quality = số cặp V khác mũ, móc, trăng / |V|. DER_vowel dùng hợp hai lỗi. DER_d_bar = số cặp D khác nét ngang / |D|. DER_all lấy số vị trí có ít nhất một lỗi trong V hoặc D chia cho |V|+|D|. Một vị trí sai cả hai vẫn chỉ tính một lần.
- Báo coverage V và D trên số ký tự GT tương ứng, kèm CER để giữ lỗi mất chữ. Không so trực tiếp DER_all với DER cũ. Ví dụ “ấ” thành “a” sai cả hai loại, DER_all bằng 1. “đ” thành “d” có DER_d_bar bằng 1, DER_vowel là NA và BCER bằng 0.

### 7.2. Matching, lỗi trùng giá trị và log-probability

- Nếu có ID dòng đáng tin cậy, ghép theo ID. Nếu không, dùng Hungarian tối đa tổng tương đồng các khóa nhận diện sẵn có, ví dụ SKU và tên hàng. Khóa trước trọng số theo schema, ngưỡng, dummy và phá hòa theo thứ tự ổn định. Ưu tiên khóa độc lập với trường đang chẩn đoán. Không chọn lại ghép cho từng cột. Nếu không có khóa phân biệt, báo tỷ lệ mơ hồ và chỉ kết luận ở mức tập giá trị. Dòng đúng khi tất cả trường yêu cầu khớp. Dòng ghép sai nội dung tạo một FP và một FN cấp dòng.
- B7 đếm mỗi trường GT có mặt đúng một lần. Gọi N là số trường có mặt, W là số trường trong N có dự đoán sai khác rỗng, M là số trường trong W có giá trị dự đoán trùng ít nhất một trường GT khác trong tài liệu. Báo M/N và M/W cạnh W/N. Khi W=0 thì M/W là NA. Giá trị trùng nhiều nguồn chỉ tính một lần. Báo riêng lỗi thiếu, invalid và giá trị phổ biến. Ví dụ M giảm từ 10 xuống 5, W từ 100 xuống 20 trên N=1.000 thì tỷ lệ giảm từ 1% xuống 0,5% trong khi tỷ trọng tăng từ 10% lên 25%.
- Với prefix cố định, teacher forcing từng ứng viên y, L(y) = Σ_t log P(y_t | prefix, y_<t). Báo L(gold)−L(rival) và L(gold)/n_g−L(rival)/n_r với n là số token ứng viên. Khóa quy ước khoảng trắng và ký tự kết thúc chung để phân biệt đáp án tiền tố. Kiểm tra ranh giới tokenizer. Ghi cả token IDs và độ dài trên dữ liệu an toàn. T và R giữ số chữ số, định dạng và đơn vị. Không diễn giải margin chuẩn hóa như thang đo chung giữa tokenizer. Thiếu logprob ứng viên thì NA.

### 7.3. Fixture 13–15

13. “đ” → “d” và “Đ” → “D” có DER_d_bar = 1 và BCER = 0.
14. GT ba dòng khác nhau, dự đoán dòng 1 và 3 đúng. Cấp dòng có TP=2, FP=0, FN=1, F1=0,8. Nếu mỗi dòng có bốn trường hiện diện thì B1 có TP=8, FP=0, FN=4.
15. Bản ghi kiểm thử giả lập có giá trị trung gian công khai 82, GT 82, JSON cuối ghi 75. Gắn trace_right_output_wrong, chấm sai đầu ra cuối. Nếu không có dữ kiện trung gian quan sát được thì cờ là NA.

## 8. Thiết kế pilot và an toàn dữ liệu

- Chọn trước 30 tài liệu trong 200, 15 mỗi ngôn ngữ, cân bằng nguồn và mức khó trong khả năng dữ liệu. Ba prompt gồm bản chính và hai cách diễn đạt tương đương, cùng schema, ví dụ và giới hạn. Tái dùng baseline nếu cấu hình trùng. Với 5 yêu cầu/tài liệu, phần thêm là 300 yêu cầu/model, tổng 5.200 cho bốn model kể cả baseline, chưa gồm profile, biến thể ảnh và thử thinking. Báo ba điểm, SD mẫu với mẫu số 2, biên độ và tỷ lệ đổi đúng/sai theo task. Không chọn prompt tốt nhất trên test. Nếu decoding ngẫu nhiên, lặp cùng seed theo cặp để tách biến thiên.
- Ước lượng q trên cặp, ICC khi có nhiều quan sát trong cụm và chi phí. Với giả định độc lập, q=0,20, d=0,05, số bất đồng M có phân phối Bin(n,0,20), số thắng A trong M có phân phối Bin(M,0,625). Cộng xác suất bác bỏ McNemar exact hai phía qua mọi M. Tại n=100, power 14,28% với alpha 0,05 hoặc 4,09% với alpha 0,05/6. Tại n=628 tương ứng 78,04% và 53,52%. Đây là minh họa kiểm định chênh lệch bằng 0. P3 mô phỏng đúng quy tắc CI vượt ε, hiệu chỉnh nhiều cặp, clustering và các mức q khả dĩ. Khi d ≤ ε không lập kế hoạch đạt power 80% cho tuyên bố vượt biên.
- Tách source_access (public/restricted/internal), origin (real/synthetic), pii_status (unknown/present/redacted_verified/no_pii_verified) và quyền sử dụng, sửa, chia sẻ, gửi API. Unknown hoặc present ở vùng kiểm duyệt hạn chế. Chỉ đưa bản đã kiểm tra vào benchmark. Che cả ảnh, text, GT, metadata, tên file, output và log trước xuất. Dùng ID ngẫu nhiên, lưu ánh xạ riêng nếu cần. Không mặc định dữ liệu công khai sạch PII hay băm đơn thuần là ẩn danh. Loại câu hỏi khi che mất bằng chứng và báo số bị loại.

## 9. Thứ tự chẩn đoán component

| Phép thử | Đo và đối chứng | Giới hạn diễn giải |
|---|---|---|
| Kích thước chữ | Đo trung vị chiều cao bbox glyph đích sau resize theo từng tile. Nếu chỉ có bbox dòng, ghi line_height_proxy. Vẽ CER, DER_tone, NumER theo khoảng pixel định trước cùng support và CI cụm. | Không suy ra ngưỡng từ số token toàn trang. Phân tầng font và nguồn. |
| Dịch lưới | Cố định canvas đủ lề, pixel nội dung, resize, token count và tile count. Dịch riêng x/y theo 0, ¼, ½ và 1 bước lưới thực sau xử lý, làm tròn và ghi offset thực. Cập nhật bbox, tránh cắt. Đo tỷ lệ đảo đúng/sai và chênh lệch điểm theo cặp. | Một bước đầy đủ là đối chứng pha khi phù hợp. Thay đổi vị trí tuyệt đối, tile và positional encoding vẫn có thể gây hiệu ứng. Không kết luận decoder vô can. |
| Thinking | Chỉ thử on/off khi được hỗ trợ. Ghép cùng ảnh và prompt, báo SelectiveAcc, VTP, E2E, số token, hit-cap ở cấu hình bản địa và ngân sách chung nếu khả thi. | Chỉ kiểm tra đầu ra trung gian công khai, có thể đối chiếu như ô trích xuất và JSON cuối. Không yêu cầu suy luận ẩn. Nếu thêm trường trung gian, tách thành điều kiện riêng. Điểm giảm chưa chứng minh prior lấn át. |
| Attention | Với lớp có attention phù hợp, ánh xạ bbox tới token theo tỷ lệ giao, chỉ lấy hàng truy vấn dự đoán đáp án. Báo tổng mass, mass/token và log[(mean_target+δ)/(mean_rival+δ)] với δ khóa trước. Ghi tỷ lệ vùng dùng chung token. | Nếu hai vùng không thể tách hoặc lớp không có trọng số tương ứng thì NA. So với vùng đối chứng và kiểm tra đầu ra khi bật hook. Không lưu ma trận đầy đủ. |
| Logit lens | Dùng final norm và output head đúng kiến trúc trên residual stream tương thích. Theo dõi token phân biệt đầu tiên dưới cùng prefix và margin chuỗi ở mục 7. Tuned lens cần fit riêng ngoài test. | Chỉ định vị giả thuyết. Không thấy đáp án ở lens chưa đủ kết luận encoder mất thông tin. Chọn lớp trên dev rồi patch trên tập độc lập. |

Thứ tự ưu tiên là kiểm tra scorer, thử prompt và kích thước chữ, chạy đối chứng ảnh, rồi mới mở hook ở một số mẫu. Đo overhead trước khi mở rộng. Chỉ quy kết cơ chế ở mức mà đối chứng thực tế cho phép.

Cơ sở tham khảo gồm [Attention is not Explanation](https://arxiv.org/abs/1902.10186), [Tuned Lens](https://arxiv.org/abs/2303.08112), [Unfaithful Explanations](https://arxiv.org/abs/2305.04388) và [Activation Patching](https://arxiv.org/abs/2309.16042). Các công trình này định hướng phương pháp, chưa xác nhận hiệu ứng trên VLM mục tiêu.
