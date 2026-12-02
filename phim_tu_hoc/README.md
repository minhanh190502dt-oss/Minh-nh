# Phim tư liệu: BÁC HỒ VỚI TINH THẦN TỰ HỌC – Từ tấm gương của Người đến khát vọng làm chủ kỷ nguyên số

Đơn vị trình chiếu: **Viện kiểm sát nhân dân khu vực 12 – Đồng Tháp**

| Thông số | Giá trị |
|---|---|
| Thời lượng | ~5 phút 38 giây |
| Khung hình | 16:9 · 1920×1080 · 25 fps · H.264 |
| Âm thanh | AAC 48 kHz stereo, chuẩn hóa -16 LUFS |
| Giọng đọc | Một giọng nam tiếng Việt duy nhất từ đầu đến cuối (MMS-TTS, đọc trọn từng câu với cùng tham số, hạ tông, EQ ấm) |
| Nhạc nền | Giao hưởng tổng hợp (dây, kèn đồng, hợp xướng, đàn hạc, timpani) – tự soạn, không vướng bản quyền |
| Phụ đề | Tiếng Việt, gắn cứng trong video + tệp `phu_de.srt` riêng |

## Tệp kết quả
- `BAC_HO_TU_HOC_KY_NGUYEN_SO_1080p.mp4` – phim hoàn chỉnh (phụ đề đã gắn vào hình).
- `phu_de.srt` – phụ đề rời (dùng khi cần tắt/bật phụ đề trên trình chiếu).

## Phân cảnh
1. **Mở đầu – Ngọn đuốc tri thức**: tiêu đề phim, đèn dầu và trang sách, thẻ chân dung Chủ tịch Hồ Chí Minh, trang sách tan thành điểm ảnh tạo thành quả cầu số.
2. **Hành trình tự học (1911)**: tàu rời Bến Nhà Rồng 05/6/1911, bản đồ hành trình Sài Gòn → Marseille, vở ghi từ mới tiếng Pháp viết tay, thẻ từ vựng.
3. **Thành quả của sự kiên trì**: tủ sách, bản thảo được sửa lỗi tiếng Pháp, báo *Le Paria* (Người cùng khổ) năm 1922.
4. **Kỷ nguyên số**: báo xưa tan thành dữ liệu, mạng nơ-ron AI, “chắt chiu từng trang sách” ↔ “tri thức kết nối toàn cầu”.
5. **Người cán bộ Kiểm sát trong kỷ nguyên số**: **ảnh Kiểm sát viên** (`assets/kiem_sat_vien.jpg`, hiển thị nguyên vẹn) + các bảng nội dung (tự học, phần mềm nghiệp vụ, bảo mật, lan tỏa).
6. **Kết thúc**: chân dung/tưởng niệm, Quốc kỳ tung bay, khẩu hiệu, dòng chữ kết phim.

Các đoạn tư liệu là **hình ảnh tái hiện** bằng đồ họa (có ghi nhãn trên hình), vì môi trường dựng phim không truy cập được kho ảnh tư liệu.

## Thêm ảnh rồi dựng lại phim
Đặt ảnh vào thư mục `assets/` đúng tên dưới đây (đuôi `.jpg`, `.jpeg` hoặc `.png`):

| Tên tệp | Dùng ở | Ghi chú |
|---|---|---|
| `kiem_sat_vien.jpg` | Cảnh 5 | Ảnh hiển thị **nguyên vẹn**: giữ đúng tỉ lệ, không cắt, không chỉnh khuôn mặt, trang phục, phù hiệu (phần trống hai bên được lấp bằng nền mờ của chính ảnh). |
| `bac_ho_chan_dung.jpg` | Cảnh 1, 6 | Chân dung Chủ tịch Hồ Chí Minh (ảnh tư liệu). |
| `nguyen_ai_quoc.jpg` | Cảnh 3 | Ảnh Nguyễn Ái Quốc thời kỳ ở Pháp, đặt cạnh báo *Le Paria*. |

Sau đó chạy:

```bash
pip install numpy pillow scipy soundfile torch transformers
python3 tts.py      # sinh lời thuyết minh + mốc thời gian (chỉ cần khi sửa lời)
python3 music.py    # tổng hợp nhạc nền
python3 render.py   # dựng hình (≈20–30 phút với 4 nhân CPU)
python3 mix.py      # trộn âm thanh, tạo phụ đề, xuất MP4
```

Xem thử một khung hình: `python3 render.py preview <cảnh> <giây> ...` → ảnh trong `build/preview/`.

Muốn thay giọng máy bằng giọng người đọc thật: thu âm từng cảnh, lưu thành `build/vo_<số cảnh>.wav` (16 kHz mono), giữ nguyên `build/timing.json` hoặc chỉnh lại mốc thời gian, rồi chạy `music.py`, `render.py`, `mix.py`.

## Cấu trúc mã nguồn
- `script_data.py` – lời thuyết minh từng phân cảnh, tiêu đề, dòng chữ kết phim.
- `tts.py` – giọng đọc tiếng Việt (facebook/mms-tts-vie): đọc trọn mỗi câu một lần để giữ một ngữ điệu, rồi chèn khoảng ngắt tại dấu câu dựa trên độ dài ký tự mô hình dự đoán.
- `render.py` – toàn bộ đồ họa, hiệu ứng phim tư liệu, chuyển cảnh.
- `music.py` – nhạc nền giao hưởng tổng hợp.
- `mix.py` – xử lý giọng, ducking nhạc, phụ đề ASS/SRT, xuất phim.
