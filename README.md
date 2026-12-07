# VietGang SwordXStaff

Công cụ Windows cho guild, hỗ trợ **Núi Cơ Thần · Khó** và **Di Tích Cung Điện Biển · Thường / Khó** trên LDPlayer 9.

## Tải và mở bản Portable

**[Tải bản mới nhất tại GitHub Releases](https://github.com/leooblivi/VietGang-SwordXStaff/releases/latest)**

Chọn file **VietGang-SwordXStaff-v0.3.1-Portable.zip**. Bản này kèm Python và thư viện; **không cần cài Python, không cần Add to PATH**.

1. Giải nén toàn bộ ZIP vào một thư mục riêng.
2. Mở **MO_VIETGANG.cmd**.
3. Cài LDPlayer 9 và tự đăng nhập game nếu máy chưa có. Chọn tiếng Việt.
4. LDPlayer: Cài đặt → Mục khác → Debug ADB → Mở kết nối cục bộ; Lưu và khởi động lại khi được yêu cầu. Hiển thị: 1600 × 900, DPI 240.
5. Trong tool: Kết nối LDPlayer → Kiểm tra kết nối.
6. Chọn ải và độ khó bằng thẻ ảnh ở Trang chủ, hoặc vào Phụ bản hằng ngày.
7. Bấm **Chỉnh mục tiêu / Đồng bộ lượt** nếu cần nhập mốc trong game và đích muốn đạt, rồi bấm **Bắt đầu** ở thanh điều khiển phía dưới.

## Sửa lỗi trong v0.3.1

Sửa vòng lặp sau khi hoàn thành Cung Điện Biển Thường / Khó: tìm đúng thẻ ải khi danh sách giữ vị trí cuộn, nhận diện Nhật Ký dù có lớp phủ, giữ đúng độ khó và chặn đếm trùng khi chuyển cảnh.

## Giao diện từ v0.3.0

Giao diện xanh đêm và vàng, nền cảnh ải thật từ game, chọn ải bằng thẻ ảnh. Các nút Bắt đầu / Tạm dừng / Dừng luôn hiện khi cuộn; phần đồng bộ lượt và lịch sử được thu gọn.

Mở app chưa chạy bot. Đóng app sẽ dừng bot và giữ tiến độ; thu nhỏ vẫn chạy.
Không chạy trực tiếp từ ZIP và không xóa riêng thư mục `_runtime`.

## Tùy chọn

- **Chạy nhanh:** bỏ Like và giảm chờ thao tác.
- **Bỏ qua nhận thưởng:** rời ải mà không nhận quà, không mua lượt Sao Mai.
- Đích `0`: không giới hạn lượt; reset tuần thì đồng bộ lại số game đang hiển thị.
- Tạm dừng / tiếp tục, nghỉ sau lượt hiện tại, lịch sử và ước tính thời gian.
- Tự mua thêm tối đa 2 lượt Sao Mai/ngày là tùy chọn, mặc định tắt.

## Cập nhật

Vào **Phiên bản & cập nhật → Lưu repo & kiểm tra → Tải bản mới**.
Dừng bot rồi bấm **Cài gói & mở lại app**. Tiến độ, nhân vật và thiết lập được giữ.
Có thể chọn ZIP phát hành đã tải về. Không chọn file “Source code (zip)” để cập nhật.

## Phát triển và tạo bản mới

Thư mục Code là mã nguồn, dành cho người phát triển. Người dùng bình thường tải bản **Portable** ở Releases.

Build trên Windows x64, đang kiểm tra với Python 3.14.7:

```bat
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe build_portable.py
```

Tăng `VERSION` trong `app_version.py` trước khi build bản mới. Upload ZIP Portable, ZIP cập nhật thường, Source ZIP và `SHA256SUMS.txt` vào Release có tag khớp phiên bản. Xem `PHAT_HANH_GITHUB.txt` để biết chi tiết.

Tool không cần tài khoản AI hay API key. Gói phát hành không chứa tài khoản game, hồ sơ nhân vật hoặc tiến độ của người tạo. Thư viện đi kèm giữ nguyên các file giấy phép trong bản phân phối.
