---
name: edit-muoi-house
description: "Lệnh Edit Muối House (chị hay gõ \"edit múi hao\", \"edit Muối\", \"edit kiểu quán\"): dựng video TikTok 1080×1920 cho quán Muối House (trà sữa, topping, phô mai viên, bình gấu…) từ video quay điện thoại. Cắt chỗ lặng, bỏ câu lặp, giọng nói nhanh hơn và rõ hơn, chữ hiệu ứng tròn đậm xanh ngọc + cam viền trắng giống mẫu \"BÌNH GẤU 29K\", phụ đề có từ vàng, zoom, rung, chớp trắng, hiệu ứng WOW khi show món, âm pop/ding/whoosh, kèm ảnh bìa. Dùng skill này mỗi khi chị gửi video quán, món ăn, khách mua hàng, hoặc nhắc tới Muối House, edit video bán hàng, làm clip TikTok cho quán, làm ảnh bìa, kể cả khi chị không gọi tên lệnh. Không dùng cho video phun xăm (đã có skill riêng)."
---

# Edit Muối House

Dựng video TikTok bán hàng cho quán **Muối House** theo kiểu chị đã duyệt. Trả lời tiếng Việt, xưng **em**, gọi **chị**, câu ngắn, không dùng từ kỹ thuật.

Mẫu tham khảo nằm trong `mau/`:
- `mau_binh_gau.png`: kiểu chữ chị muốn.
- `ke_hoach_pho_mai_vien.json`: kế hoạch của video "khách ghiền phô mai viên, mua luôn 3 phần", chị đã khen. Mở file này ra xem trước khi viết kế hoạch mới.
- `anh_bia_pho_mai_vien.json` / `.jpg`: ảnh bìa.

`<skill>` là thư mục chứa file này. Công cụ nằm trong `<skill>/scripts/`.

## Kiểu đã chốt (đừng tự đổi)
- **Chữ hiệu ứng:** font Baloo 2 ExtraBold (có sẵn trong `assets/fonts`), viền trắng dày, bóng mờ, nghiêng 3–6°.
  - Màu chính **xanh ngọc** (`xanh`), chữ cần nhấn **cam** (`cam`), số lượng hoặc giá có thể dùng **đỏ** (`do`) / **vàng** (`vang`).
  - Câu ngắn 1–3 chữ, viết HOA cho chữ chính ("3 PHẦN!!", "NGON GHÊ", "SHOW HÀNG").
  - Kèm 1 emoji cho vui (🧀😋😱😍🤩🔥👋).
- **Hook 0–2 giây:** cảnh món ăn đẹp nhất, 3 dòng chữ to: ý chính xanh ngọc / tên món cam / chi tiết gây tò mò. Bên dưới là câu chị nói tóm ý đó (dùng `"tieng"` để lấy tiếng chỗ khác đè lên hình).
- **Phụ đề:** chữ trắng viền đen, 1–3 từ khoá tô vàng. Đặt ở y≈1330 cho khỏi bị nút TikTok che. Lời phụ đề phải đúng lời chị nói.
- **Nhịp:**
  - Giọng nhanh 1,1 lần (`toc_do`).
  - Cắt hết chỗ lặng ≥ 0,35 giây.
  - Câu chị nói lặp lại thì giữ lần hay nhất.
  - Mỗi lần cắt có giật zoom nhẹ.
  - Chớp trắng ở chuyển cảnh lớn: hook → thân, thân → kết.
- **Khúc show món phải có hiệu ứng WOW** (chị dặn riêng: "show ra thì phải có show effect cho món nhìn đã mắt"). Dùng khóa `"wow"`:
  - Cho đoạn đó quay chậm (`toc_do` 0.75, `am_luong` 0.35).
  - Zoom vào món, tia sáng vàng xoay sau món, quầng sáng, viền tối, sao lấp lánh, món tươi sáng hơn.
  - Tự có tiếng whoosh + lấp lánh + ding, kèm chữ "WOW!!" 🤩 đập vào.
  - `x`,`y` là chỗ món ăn nằm trên khung 1080×1920: chụp khung hình để đo.
- **Chữ đập mạnh** (`slam` + `rung` + tiếng `boom`) cho 2–4 khoảnh khắc đắt nhất, ví dụ "3 PHẦN!!", "GHIỀN", "BÁ CHÁY".
- **Kết:** cảnh cuối + "tên món" cam + lời mời "Ghé ăn thử nha! 👋".
- **Âm:**
  - Giọng −14 LUFS: đã lọc ồn, cắt tiếng ù, nhấn độ rõ giọng.
  - Hiệu ứng nằm dưới giọng.
  - Không chèn nhạc nền, trừ khi chị gửi nhạc. Nhắc chị chọn nhạc đang thịnh trên TikTok, để khoảng 10–15%.
- **Màu:** chỉ tăng nhẹ độ tươi và độ nét. Không đổi màu món.

## Các bước

**0. Cài (lần đầu):** `pip install faster-whisper soundfile pillow numpy`. Máy cần có ffmpeg.

**1. Lấy video.**
- Link Google Drive: tải thẳng bằng `curl -L -o ten.MOV "https://drive.usercontent.google.com/download?id=<ID>&export=download&confirm=t"`. Nếu không được thì dùng công cụ Google Drive.
- Để mỗi video trong thư mục riêng (`raw/`).

**2. Chuẩn bị:** `python <skill>/scripts/chuan_bi.py px raw/*.MOV`
- Công cụ chuyển từng video về 1080×1920.
- Video 4K iPhone mà xử lý nhiều file cùng lúc sẽ hết RAM, nên **không bỏ bước này**.
- Có video HDR thì nhắc chị xem lại màu.

**3. Xem hình:** chụp ảnh ghép nhiều khung mỗi video (`ffmpeg … fps=N/thời_lượng,scale=270:-1,drawtext=pts,tile=6x2`) để biết cảnh nào đẹp, món nằm đâu, ai đang nói.

**4. Chép lời:** `python <skill>/scripts/chep_loi.py px/<video>.mov --goi-y "Khách nhà em ghiền <tên món>."`
- Máy chép giọng miền Nam hay sai, ví dụ "phô mì riêng" là "phô mai viên", "gèm" là "ghiền". Đọc theo nghĩa.
- Video ngắn, chép ra câu kiểu "Hãy subscribe cho kênh…" là máy tự bịa trên khúc không có tiếng: bỏ qua, coi như không có lời.
- Câu nào không chắc thì **ghi rõ cho chị** khi giao, đừng im lặng tự đoán.

**5. Viết kế hoạch** `ke_hoach.json` (chép từ `mau/ke_hoach_pho_mai_vien.json` rồi sửa; định dạng đầy đủ ở đầu `scripts/dung.py`).
- Thứ tự kể: hook (kết quả gây tò mò) → chuyện xảy ra → khoảnh khắc đắt (chữ đập) → **show món (WOW)** → ăn thử / khen → kết mời ghé.
- Mốc chữ và phụ đề viết theo **giây của video gốc** (`{"doan":k,"giay":x}`), công cụ tự đổi sang giây sau cắt.
- Chạy `python <skill>/scripts/dung.py ke_hoach.json --moc` để xem mốc từng đoạn.

**6. Dựng + kiểm tra:** `python <skill>/scripts/dung.py ke_hoach.json --khung <giây hook> <giây chữ đập> <giây wow> <giây kết>`
- Mở các ảnh `_khung_*.jpg` ra xem: chữ có dấu đúng không, emoji có đè chữ không, chữ có sát mép không, món có bị che không, phụ đề có tràn không.
- Sửa rồi dựng lại. Khoảng 2 phút cho video 30 giây.

**7. Ảnh bìa:** chép `mau/anh_bia_pho_mai_vien.json`, đổi chữ + khung nền (cảnh món rõ nhất) rồi chạy `python <skill>/scripts/anh_bia.py anh_bia.json`.
- Chữ đặt trong khoảng y 300–1100 để ô vuông trên trang cá nhân TikTok vẫn thấy đủ.
- Xem ảnh, sửa chỗ chữ đè nhau.

**8. Giao:** gửi chị file mp4 + ảnh bìa (đặt tên `Ten_mon_v1.mp4`; mỗi lần sửa thì lên `_v2`, `_v3`). Kèm:
- Video làm gì ở giây nào (ngắn gọn).
- **Những câu em không chắc lời.**
- Gợi ý chú thích đăng bài có hashtag (#muoihouse #longxuyen #<món> #xuhuong) và kiểm chính tả chú thích chị gõ (ví dụ "SALLER" → "SELLER").
- Hỏi chị có muốn gắn giá / tên quán lên video không.

## Những điều chị thích / không thích
- Thích: chữ to tròn màu xanh ngọc + cam như mẫu bình gấu, có emoji, video nhanh gọn, giọng rõ, **khúc show món phải "wow"**.
- Không để: chữ đè nhau, emoji che chữ, chữ sát mép, phụ đề sai lời, khoảng lặng dài, video nhìn "trơn" không hiệu ứng.
- Tên quán là **Muối House**. Bảng chữ khác lọt vào nền video (ví dụ "Trà Sữa Thơm Trà") không phải tên quán, đừng ghi nhầm. Giá món nào chưa biết thì hỏi chị, đừng tự bịa.
