# Changelog

Tất cả các thay đổi đáng chú ý của dự án **ATaxRadar** đều được ghi nhận tại đây.

## [v1.3.0] - 2026-12-03
### Added
- **Bộ chọn 4 chế độ quét thông minh trên Topbar:**
  - `Hôm nay (Thông minh)` *(mặc định)*: Lấy bài đúng ngày hiện tại + bắt công văn mới đăng lên web hôm nay có ngày ký trong 3 ngày cùng tháng.
  - `7 ngày gần nhất`: Quét bù sau cuối tuần/nghỉ lễ.
  - `Trong tháng này`: Lấy toàn bộ bài trong tháng hiện tại (`MM/YYYY`), chặn tuyệt đối bài tháng trước.
  - `Tất cả`: Quét không giới hạn ngày.
- Cột `post_date_iso` (`YYYY-MM-DD`) trong SQLite kèm tự động migration & backfill dữ liệu cũ.
- Thẻ thống kê **Bài Trong Tháng** trên Dashboard và nút **`🧹 Dọn tháng cũ`** 1-click.
- Xuất bản bản thực thi `dist/ATaxRadar.exe` trực tiếp trên GitHub kèm giao diện tài liệu chuẩn Open Source.

### Improved
- Nâng cấp thuật toán bóc tách ngày: ưu tiên thẻ `<time>` / class ngày trong container hẹp (≤ 450 ký tự), loại bỏ ngày hiệu lực tương lai và tránh nhận nhầm ngày văn bản cũ trích dẫn trong tiêu đề.

## [v1.2.0] - 2026-11-20
### Fixed
- **Khử trùng lặp đa tầng (Multi-Layer Deduplication):** Chống trùng lặp cả theo tiêu đề chuẩn hóa và URL (khắc phục lỗi 1 công văn trên cổng Tổng Cục Thuế có 2 link khác nhau bị lặp 2 dòng).
- Tự động dọn dẹp các bản ghi trùng lặp sẵn có trong database khi khởi động.

## [v1.1.0] - 2026-11-18
### Added
- Bộ lọc bài đăng theo ngày quét (`post_date`) và hiển thị cột **Ngày Đăng** trên bảng cảnh báo.
- Biểu tượng **Chim Hạc** nhúng trực tiếp vào file thực thi `ATaxRadar.exe`.
- Tự động cài đặt cố định vào `D:\TaxRadar\` (fallback `C:\TaxRadar\`) và tạo lối tắt Desktop tự động.

## [v1.0.0] - 2026-11-08
### Added
- Phiên bản đầu tiên của **ATaxRadar (Tax & Accounting Law Radar - Manager Edition)**.
- Động cơ quét song song đa luồng (6 workers) giám sát 8 cổng thông tin Thuế & Kế toán.
- Giao diện quản trị phong cách cPanel không phụ thuộc CDN ngoài.
- Công cụ so sánh văn bản (`difflib`) & chuyển đổi mạng Localhost / TryCloudflare HTTPS.
