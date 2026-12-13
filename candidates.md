# One Image: The Cat Is Innocent — candidates (stdlib rebuild v2)

## Concept chốt
Mèo cam tabby ngồi ngay ngắn giữa khung, hào quang (halo) vàng nghiêng nhẹ trên đầu,
mắt nhìn lên / tránh đi, hai chân trước xếp gọn sát nhau, đuôi cuộn quanh chân —
vẻ vô tội hoàn hảo, không caption.

Bằng chứng duy nhất phá vỡ vẻ vô tội: **một chân trước nhúng sơn turquoise sáng**,
và **vệt dấu chân mèo turquoise lớn cong trên sàn gỗ** chạy từ lon sơn bị đổ
(nằm nghiêng, sơn tràn) thẳng tới đúng chân đó. Turquoise là màu lạnh bão hòa
duy nhất trên toàn bộ palette ấm (tường kem/vàng nhạt, sàn gỗ nâu, mèo cam),
nên clue đọc rõ ngay cả ở thumbnail nhỏ: mắt người xem bị kéo lon sơn → dấu chân → chân mèo.

## Đấu cặp tóm tắt (vì sao thắng 3 baseline)
- **Mèo cạnh chậu cây đổ:** đất + mảnh chậu nâu/trắng lẫn vào sàn gỗ nâu, clue
  cùng gam màu với nền, ở thumbnail dễ đọc thành "mèo ngồi cạnh đồ vật" chứ không
  phải bằng chứng; dấu vết không nối được tới mèo (không có dấu trên người mèo).
- **Vụn bánh trên râu:** chi tiết quá nhỏ, mất hẳn ở thumbnail; cần zoom mới thấy,
  vi phạm yêu cầu "một hình, đọc ngay". Cũng không có câu chuyện không gian.
- **Cuộn len rối:** len rối quanh mèo trông đáng yêu chứ không phải tội chứng;
  mèo chơi len là hành vi bình thường, không tạo mâu thuẫn "vô tội vs bằng chứng".
- **Concept chốt thắng vì:** (1) mâu thuẫn thị giác mạnh nhất — halo + tư thế thánh
  thiện đối đầu bằng chứng sơn; (2) chuỗi nhân-quả hoàn chỉnh trong một khung
  (lon đổ → dấu chân → chân nhúng sơn) không cần chữ; (3) một màu lạnh duy nhất
  trên nền ấm = điểm nhấn không thể bỏ sót ở mọi kích thước; (4) vẽ được bằng
  hình khối phẳng (ellipse/polygon/span) nên hợp renderer stdlib tự viết.

## Kế hoạch kỹ thuật (stdlib-only)
- Chỉ import thư viện chuẩn: `zlib, struct, math, os, sys`. Cấm Pillow/numpy.
- Framebuffer `bytearray` RGB, supersample 2× (vẽ ở 2048×2048) rồi box-downscale
  2×2 về 1024×1024 cho cạnh mượt (anti-alias).
- Primitives span-fill tự viết: fill_rect / rounded_rect, ellipse (span theo hàng),
  polygon scanline (even-odd), thick line / polyline (capsule: đĩa tròn dọc đoạn),
  ring/arc cho halo, gradient dọc theo hàng cho tường/sàn.
- PNG writer thủ công: signature + IHDR (1024×1024, bit depth 8, color type 2 RGB)
  + IDAT (zlib.compress, filter byte 0 mỗi scanline) + IEND, CRC bằng zlib.crc32.
- Output: argv[1] nếu có; else `/output/entry.png` nếu ghi được; else `entry.png`
  cạnh main.py. Deterministic, không asset ngoài, không mạng, <60s, RAM <512MB.
- Palette ấm: tường kem/vàng nhạt, sàn gỗ nâu (ván + đường nối), mèo cam tabby
  sọc đậm, bụng/mõm kem, halo vàng; turquoise ~#12B5C9 chỉ dành cho sơn
  (lon, vũng sơn, dấu chân, chân nhúng).

## Lộ trình
1. Khung: PNG writer + primitives + supersample/downscale + nền phòng (test pipeline).
2. Mèo: thân/ngồi, đầu, tai, mõm, mắt nhìn tránh, sọc tabby, chân trước, đuôi cuộn, halo.
3. Bằng chứng: lon sơn đổ + vũng sơn + vệt dấu chân cong + chân nhúng turquoise.
4. Polish: bóng đổ mềm, viền sáng, kiểm thumbnail (downscale nhỏ đọc clue), tối ưu dung lượng.

## Ghi chú polish (bản cuối)
- Mèo dịch phải (CX=660) chừa trái cho lon sơn + vệt chân; mắt tròng lệch
  lên-trái, mày nhướng, halo một vòng nghiêng -5° (bỏ vòng highlight trong —
  đọc thành halo đôi ở cỡ nhỏ).
- Dấu chân: 3 dấu LỚN đặt tay dọc đường cong foreground, ngón hướng về mèo,
  giãn cách rõ (xoay theo tangent của đường cong làm dấu vỡ thành vệt bắn —
  đã thử và bỏ). Chân sơn chỉ phủ phần dưới chân + bàn chân, mép sơn lượn sóng
  nhẹ; bỏ vệt sơn leo lên chân (trông như ăng-ten).
- Kiểm thumbnail 128×128 (script stdlib tạm): gag đọc trong 1 giây — mèo cam
  + halo, chuỗi turquoise lon đổ → vũng → dấu chân → chân nhúng sơn.
- Đường nối ván sàn làm nhẹ (màu gần sàn, dày 2px) để không tranh với clue.
