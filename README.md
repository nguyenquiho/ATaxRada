# 🦩 ATaxRadar - Tax & Accounting Law Radar
> **Công cụ theo dõi, quét tự động và cảnh báo dự thảo, văn bản mới về Kế toán - Thuế dành cho cấp Quản lý (Manager Edition)**

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Framework-Flask%203.x-black.svg)](https://flask.palletsprojects.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Platform: Windows](https://img.shields.io/badge/Platform-Windows%2010%20%7C%2011-0078D6.svg)]()

---

## ⬇️ Tải Về & Cài Đặt Nhanh (Không Cần Cài Python)

👉 **[Bấm vào đây để tải trực tiếp ATaxRadar.exe](https://github.com/nguyenquiho/ATaxRada/raw/main/dist/ATaxRadar.exe)** *(~13.6 MB — bản Windows 64-bit)*

**Cách dùng chỉ trong 1 bước:**
1. Tải file `ATaxRadar.exe` về máy.
2. Nhấp đúp chuột để chạy *(nếu Windows SmartScreen hỏi xác nhận, bấm **More info → Run anyway**)*.
3. Phần mềm sẽ tự động sao chép vào **`D:\TaxRadar\`**, tạo biểu tượng **ATaxRadar** ngoài Desktop và tự bật giao diện web lên để sử dụng ngay!

---

## 📌 Giới thiệu tổng quan

**ATaxRadar** (*"A"* là viết tắt của **Accounting**) là một giải pháp desktop web-app chạy cục bộ (local application) giúp các Trưởng phòng Tài chính - Kế toán, Kế toán trưởng và Ban Quản lý doanh nghiệp tự động giám sát, phát hiện sớm các **Dự thảo luật, Nghị định, Thông tư, Công văn hướng dẫn và Điểm mới về Thuế - Kế toán** từ các cơ quan Nhà nước và tổ chức uy tín hàng đầu Việt Nam.

Toàn bộ ứng dụng được thiết kế theo phong cách bảng điều khiển **cPanel Dashboard** (Tone Navy sang trọng `#1d2939`, viền cam thương hiệu `#ff6c2c`), nhận diện với biểu tượng **Chim Hạc Văn Lang** biểu trưng cho sự mẫn tiệp, chính trực và thanh cao của nghề tài chính.

---

## ✨ Tính Năng Nổi Bật

### 1. ⚡ Động cơ Quét Đa Luồng Song Song (Parallel Multi-threading Radar)
- Sử dụng `concurrent.futures.ThreadPoolExecutor` quét đồng thời toàn bộ các nguồn dữ liệu thay vì quét tuần tự.
- Thời gian quét 8 nguồn rút ngắn xuống chỉ còn **~10-12 giây**.
- Cơ chế chống nghẽn với `timeout=6s` và bỏ qua chứng chỉ SSL không an toàn của các cổng thông tin dịch vụ công.

### 2. 🏛️ Giám Sát Sẵn 8 Nguồn Dữ Liệu Cốt Lõi (Kèm Hỗ Trợ Custom)
1. **Chính Phủ - Dự thảo Online:** `https://chinhphu.vn/du-thao-vbqppl`
2. **Bộ Tài Chính - Cổng TTĐT & Lấy ý kiến Dự thảo:** `https://mof.gov.vn/webcenter/portal/btc/r/cd/dtvb`
3. **Tổng Cục Thuế - Văn bản & Tin mới:** `https://www.gdt.gov.vn/wps/portal/home/documents`
4. **VCCI - Dự thảo Pháp luật Doanh nghiệp:** `https://vibonline.com.vn/du-thao`
5. **LuatVietnam - Văn bản Thuế & Kế toán:** `https://luatvietnam.vn/thue-phi-le-phi-15-f1.html`
6. **Thư Viện Pháp Luật - Thuế & Lệ phí mới:** `https://thuvienphapluat.vn/van-ban-moi/van-ban-thue-phi-le-phi`
7. **Thời báo Tài chính Việt Nam - Thuế:** `https://thoibaotaichinhvietnam.vn/thue-hai-quan`
8. **KPMG Vietnam - Tax & Business Insights:** `https://kpmg.com/vn/vi/home/insights.html`
*(Hỗ trợ thêm nguồn tùy chỉnh, chỉnh sửa từ khóa, xóa nguồn và quét riêng từng nguồn).*

### 3. 📅 Bộ Lọc Phạm Vi Thời Gian Thông Minh 4 Chế Độ & Đối Chiếu Biến Động
- **4 Chế độ quét linh hoạt trên thanh công cụ (chặn triệt để văn bản cũ từ các tháng trước):**
  - `📅 Hôm nay (Thông minh)` *(Mặc định)*: Lấy bài đăng đúng ngày hiện tại + tự động bắt các công văn mới đăng lên web hôm nay có ngày ký trong vòng 3 ngày cùng tháng (tránh lọt văn bản trễ nhịp ban hành).
  - `⚡ 7 ngày gần nhất`: Quét bù sau cuối tuần/nghỉ lễ.
  - `📆 Trong tháng này`: Lấy toàn bộ văn bản ban hành trong tháng hiện tại (`MM/YYYY`), chặn tuyệt đối bài của các tháng trước.
  - `🌐 Tất cả`: Quét toàn bộ trang nguồn khi cần rà soát sâu.
- **Thuật toán bóc tách ngày thông minh (`post_date_iso`):** Ưu tiên thẻ `<time>` / class ngày trong từng khối bài viết hẹp, chọn ngày ban hành gần nhất ≤ hôm nay để không nhầm với ngày của Nghị định cũ được trích dẫn hoặc ngày hiệu lực tương lai; lưu chuẩn ISO `YYYY-MM-DD` và chống trùng lặp đa tầng theo cả tiêu đề lẫn URL.
- **Dọn bài tháng cũ 1-click:** Nút `🧹 Dọn tháng cũ` giúp xóa nhanh các thông báo thuộc các tháng trước.
- **Auto Snapshot Diff:** Tự động dùng `difflib` so sánh danh sách bài viết giữa các lần quét (`+ MỚI ĐĂNG` / `- ĐÃ GỠ / CŨ`).

### 4. ⚖️ Công Cụ So Sánh Văn Bản Trực Tiếp (Manual Diff Tool)
- Cung cấp 2 khung văn bản: **Điều khoản cũ / Hiện hành** đối chiếu với **Dự thảo mới / Sửa đổi**.
- Hiển thị trực quan theo thời gian thực:
  - `<ins>` Màu xanh lá: Nội dung bổ sung, sửa đổi mới.
  - `<del>` Màu đỏ gạch ngang: Nội dung bị bãi bỏ hoặc thay thế.
- Tích hợp nút **"Nạp Mẫu So Sánh Thuế"** để thử nghiệm ngay lập tức.

### 5. 🌐 Chuyển Đổi Mạng Linh Hoạt (Network Switcher)
- **Localhost (127.0.0.1:5055):** Chạy khép kín, tuyệt đối bảo mật dữ liệu nội bộ.
- **TryCloudflare Public:** Tự động tải `cloudflared.exe` nếu chưa có, chạy ngầm không bung cửa sổ đen, tạo đường hầm HTTPS an toàn (`https://*.trycloudflare.com`) kèm nút Copy Link để quản lý có thể xem trên điện thoại hoặc chia sẻ đồng nghiệp.

### 6. 🚀 Tự Động Cài Đặt & Mặc Định Cố Định Tại `D:\TaxRadar`
- Khi chạy bản đóng gói `.exe`:
  - Mặc định lưu trữ database và tài nguyên tại **`D:\TaxRadar`** (tự động chuyển `C:\TaxRadar` nếu máy không có ổ D).
  - Tự động sao chép chính nó vào thư mục chuẩn và tạo lối tắt **Desktop Shortcut (ATaxRadar.lnk)** với biểu tượng Chim Hạc.

---

## 🏗️ Cấu Trúc Thư Mục Dự Án

```text
d:\projects\ATaxRada\
├── app.py                 # Backend Flask + Scraping & Diff Engine + Native cPanel UI
├── requirements.txt       # Danh sách thư viện Python phụ thuộc
├── run_local.bat          # Script tự động khởi tạo .venv và chạy dev local
├── build_exe.bat          # Script đóng gói thành 1 file ATaxRadar.exe duy nhất
├── CaiDat_TaxRadar.bat    # Script 1-click cài đặt vào D:\TaxRadar cho người dùng cuối
├── app_icon.ico           # Biểu tượng Chim Hạc đa kích thước (16x16 -> 256x256)
├── app_icon.png           # File ảnh logo gốc độ phân giải cao
├── .gitignore             # Danh sách loại trừ tệp tạm thời
├── README.md              # Tài liệu dự án
└── dist/                  # Thư mục chứa sản phẩm sau khi build
    ├── ATaxRadar.exe      # File chạy độc lập duy nhất (đã nhúng icon Chim Hạc)
    ├── CaiDat_TaxRadar.bat# Script cài đặt tiện lợi
    ├── app_icon.ico       # Icon gốc
    └── tax_radar_data.db  # Database SQLite chứa sẵn 59 văn bản mẫu
```

---

## 🚀 Hướng Dẫn Sử Dụng

### Cách 1: Chạy trực tiếp từ mã nguồn Python (Dành cho Developer)

1. **Yêu cầu:** Đã cài Python 3.10 trở lên trên máy tính.
2. **Khởi chạy:** Nhấp đúp chuột vào file:
   ```cmd
   run_local.bat
   ```
   *Script sẽ tự động tạo `.venv`, cài đặt các thư viện từ `requirements.txt` và khởi chạy server tại `http://127.0.0.1:5055` (tự động mở trình duyệt sau 1.5 giây).*

---

### Cách 2: Đóng gói thành file `.exe` độc lập (Dành cho người phân phối)

1. Nhấp đúp chuột vào file:
   ```cmd
   build_exe.bat
   ```
2. Sau khi quá trình đóng gói hoàn tất, toàn bộ sản phẩm nằm trong thư mục `dist\`:
   - `dist\ATaxRadar.exe` (File thực thi độc lập ~13.6MB, đã nhúng icon Chim Hạc).
   - `dist\CaiDat_TaxRadar.bat` (Script hỗ trợ cài đặt nhanh).
   - `dist\tax_radar_data.db` (Database mẫu).

---

### Cách 3: Cài đặt và sử dụng trên máy người dùng cuối (Không cần cài Python)

Bạn chỉ cần gửi file **`ATaxRadar.exe`** (hoặc cả thư mục `dist`) cho người dùng:
- **Cách nhanh nhất:** Người dùng nhấp đúp vào `ATaxRadar.exe` ở bất kỳ đâu (Downloads, USB, Desktop). Phần mềm sẽ tự động:
  1. Tạo thư mục cố định `D:\TaxRadar\`.
  2. Tạo biểu tượng lối tắt **ATaxRadar** ngoài màn hình Desktop.
  3. Bật trình duyệt web lên và sẵn sàng sử dụng.
- **Cách trọn gói:** Nhấp đúp vào `CaiDat_TaxRadar.bat` để script tự động bố trí toàn bộ thư mục và khởi chạy.

---

## ⚙️ Cấu Hình Kỹ Thuật

- **Backend:** Python 3.12, Flask 3.x
- **Database:** SQLite 3 (`tax_radar_data.db`), truy vấn thuần không phụ thuộc ORM cồng kềnh.
- **Frontend:** Single-file Embedded HTML5/CSS3/Vanilla JS, loại bỏ 100% phụ thuộc CDN ngoài để khởi động tức thì trong 0.05 giây.
- **Packaging:** PyInstaller 6.x (`--onefile --icon=app_icon.ico`).

---

## 📄 Bản quyền & Tác giả

Phát triển bởi **Qui Ho Nguyen** ([@nguyenquiho](https://github.com/nguyenquiho)).

Phát hành theo giấy phép [MIT License](LICENSE).
