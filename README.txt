VIETGANG SWORDXSTAFF v0.3.0 — BẮT ĐẦU Ở ĐÂY
Chạy Núi Cơ Thần · Khó hoặc Di Tích Cung Điện Biển · Thường / Khó trên Windows và LDPlayer 9.

CÀI LẦN ĐẦU
1. Giải nén TOÀN BỘ ZIP vào một thư mục riêng. Không chạy ngay trong ZIP.
2. Cài Python 3.11 trở lên, nhớ chọn Add Python to PATH:
   https://www.python.org/downloads/windows/
3. Nhấp đúp CAI_DAT.cmd một lần, đợi báo cài xong. Bước này cần mạng.

THIẾT LẬP LDPLAYER MỘT LẦN
4. Trong LDPlayer: Cài đặt → Mục khác → Debug ADB → Mở kết nối cục bộ.
   Bấm Lưu, khởi động lại LDPlayer khi được yêu cầu.
5. Cài đặt → Hiển thị → Ngang → 1600 × 900, DPI 240 → Lưu.
   Mở game, tự đăng nhập nhân vật và chọn tiếng Việt.
   Ảnh thiết bị 900 × 1600 là bình thường vì game chạy dọc.
   Xem HUONG_DAN.html nếu cần hình minh họa.

CHẠY HẰNG NGÀY
6. Nhấp đúp VietGang SwordXStaff.cmd.
7. Vào Kết nối LDPlayer → Kiểm tra kết nối. Nếu chưa tìm thấy ADB,
   chọn adb.exe trong thư mục cài LDPlayer rồi kiểm tra lại.
8. Vào Phụ bản hằng ngày, chọn ải và độ khó. Nhập số lượt hiện tại trong game và Đích muốn đạt,
   rồi bấm Đồng bộ lượt. Ví dụ hiện tại 14, đích 500: chạy thêm 486 lượt.
   Đích 0 = không giới hạn. Sau khi game reset tuần, đồng bộ lại mốc hiện tại.
9. Nếu chỉ chạy thành tích: bật Chạy nhanh và Bỏ qua nhận thưởng.
   Chạy nhanh bỏ Like. Bỏ nhận thưởng sẽ không nhận quà và không mua lượt Sao Mai.
10. Để game ở màn Nhà hoặc màn phụ bản, rồi bấm Bắt đầu.

TẠM DỪNG / TẮT
- Tạm dừng → Tiếp tục để nghỉ rồi chạy lại.
- Nghỉ sau lượt hiện tại: hoàn tất lượt rồi tạm dừng.
- Đóng dấu × sẽ dừng bot và lưu tiến độ. Thu nhỏ cửa sổ vẫn chạy.
- Lần sau mở đúng thư mục này để dùng tiếp dữ liệu cũ.
- Tự mua thêm 2 lượt Sao Mai là tùy chọn, mặc định tắt cho người mới.

CẬP NHẬT
- Vào Phiên bản & cập nhật. Khi guild có repo GitHub công khai, nhập
  tên-tài-khoản/tên-repo → Lưu repo & kiểm tra → Tải bản mới.
- Hoặc bấm Chọn ZIP đã tải… và chọn ZIP phát hành của tool.
- Dừng bot, bấm Cài gói & mở lại app. App sẽ đóng rồi mở lại; bấm Bắt đầu để chạy tiếp.
- Tiến độ, lịch sử, nhân vật và cài đặt được giữ. Bản cũ nằm ở _updates/backups.
- Không chọn gói Source code ZIP của GitHub để cập nhật.

NẾU KHÔNG CHẠY
- Không có Python: cài lại với Add Python to PATH, mở lại CAI_DAT.cmd.
- Không thấy thiết bị: mở LDPlayer, bật ADB cục bộ và khởi động lại khi cần.
- Nhận sai nút: kiểm tra tiếng Việt, 1600 × 900 và DPI 240.
- LDPlayer ngốn bộ nhớ sau khi treo lâu: dừng bot, tắt hẳn rồi mở lại LDPlayer.

Tool chạy trên máy, không cần tài khoản AI hoặc API key. Gói này không gồm
Python, LDPlayer, game, hay dữ liệu cá nhân của người tạo tool.
