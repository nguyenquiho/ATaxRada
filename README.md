<div align="center">

<img src="docs/banner.svg" alt="ATaxRadar Banner" width="100%" />

<br /><br />

<img src="app_icon.png" alt="ATaxRadar Logo" width="88" height="88" style="border-radius: 18px;" />

<h1>ATaxRadar</h1>

<p>
  <strong>Accounting &amp; Tax Law Radar — Manager Edition</strong><br />
  <em>Công cụ giám sát, quét đa luồng và cảnh báo sớm dự thảo, thông tư, nghị định về Kế toán &amp; Thuế dành cho cấp Quản lý.</em>
</p>

<!-- Primary Download CTA -->
<p>
  <a href="https://github.com/nguyenquiho/ATaxRada/raw/main/dist/ATaxRadar.exe">
    <img src="https://img.shields.io/badge/⬇_TẢI_NGAY-ATaxRadar.exe_(Windows_64--bit)-ff6c2c?style=for-the-badge&logo=windows&logoColor=white" alt="Tải ATaxRadar.exe" />
  </a>
</p>

<!-- Tech & Status Badges -->
<p>
  <img src="https://img.shields.io/badge/Version-v1.3.0-1d2939?style=flat-square" alt="Version" />
  <img src="https://img.shields.io/badge/Platform-Windows%2010%20%7C%2011-0078D6?style=flat-square&logo=windows&logoColor=white" alt="Platform" />
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/Flask-3.x-000000?style=flat-square&logo=flask&logoColor=white" alt="Flask" />
  <img src="https://img.shields.io/badge/SQLite-3-003B57?style=flat-square&logo=sqlite&logoColor=white" alt="SQLite" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-10b981?style=flat-square" alt="MIT License" /></a>
</p>

<!-- Quick Navigation -->
<p>
  <a href="#-tải-về--cài-đặt-nhanh">Tải về nhanh</a> •
  <a href="#-tính-năng-nổi-bật">Tính năng</a> •
  <a href="#-4-chế-độ-lọc-thời-gian-thông-minh">4 Chế độ quét</a> •
  <a href="#-8-nguồn-giám-sát-chính-thống">Nguồn dữ liệu</a> •
  <a href="#-kiến-trúc-hệ-thống">Kiến trúc</a> •
  <a href="#-dành-cho-developer">Developer</a> •
  <a href="#-câu-hỏi-thường-gặp-faq">FAQ</a>
</p>

</div>

---

## ⬇️ Tải Về & Cài Đặt Nhanh

> [!TIP]
> **Không cần cài Python hay bất kỳ thư viện nào.** Chỉ cần tải duy nhất 1 file thực thi độc lập (~13.6 MB) và nhấp đúp để sử dụng ngay.

| Gói tải về | Dung lượng | Phù hợp cho | Liên kết tải |
| :--- | :---: | :--- | :---: |
| **`ATaxRadar.exe`** *(Standalone)* | `~13.6 MB` | Kế toán trưởng, Trưởng phòng Thuế, Quản lý (Windows 10/11) | [![Download](https://img.shields.io/badge/Download-.EXE-ff6c2c?style=flat-square)](https://github.com/nguyenquiho/ATaxRada/raw/main/dist/ATaxRadar.exe) |
| **Mã nguồn Python** | `< 200 KB` | Developer muốn tùy biến hoặc tự build lại | [![Clone](https://img.shields.io/badge/Source-GitHub-1d2939?style=flat-square)](https://github.com/nguyenquiho/ATaxRada) |

**Hướng dẫn cài đặt 30 giây:**
1. Bấm nút **Download `.EXE`** ở trên để tải `ATaxRadar.exe`.
2. Nhấp đúp vào `ATaxRadar.exe` *(nếu Windows SmartScreen hiện hộp thoại bảo vệ, chọn **More info → Run anyway**)*.
3. Ứng dụng sẽ **tự động cài đặt cố định vào `D:\TaxRadar\`**, tạo biểu tượng **ATaxRadar (Chim Hạc)** ngoài màn hình Desktop và tự mở bảng điều khiển tại `http://127.0.0.1:5055`.

---

## ✨ Tính Năng Nổi Bật

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>⚡ Quét Đa Luồng Siêu Tốc</h3>
      Sử dụng <code>ThreadPoolExecutor</code> (6 luồng song song) với cơ chế chống nghẽn <code>timeout=6s</code>, quét trọn 8 cổng thông tin chỉ trong <b>~5–10 giây</b>.
    </td>
    <td width="50%" valign="top">
      <h3>📅 Lọc Ngày Thông Minh 4 Chế Độ</h3>
      Tự động bóc tách ngày ban hành chuẩn ISO (<code>YYYY-MM-DD</code>), ưu tiên thẻ <code>&lt;time&gt;</code>, bỏ qua ngày trích dẫn cũ và ngày hiệu lực tương lai — <b>chặn tuyệt đối thông tư cũ từ các tháng trước</b>.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>🛡️ Khử Trùng Lặp Đa Tầng</h3>
      Chuẩn hóa tiêu đề &amp; URL ngay khi bóc tách kết hợp kiểm tra trùng trên SQLite, loại bỏ hoàn toàn lỗi 1 công văn xuất hiện 2 lần trên các cổng dịch vụ công.
    </td>
    <td width="50%" valign="top">
      <h3>⚖️ Đối Chiếu Văn Bản (Law Diff)</h3>
      Tích hợp công cụ <code>difflib</code> tự động ghi nhận biến động <b>+ MỚI ĐĂNG / - ĐÃ GỠ</b> giữa các lần quét, kèm khung so sánh trực tiếp Điều khoản cũ ↔ Dự thảo mới.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>🌐 Chia Sẻ Từ Xa (TryCloudflare)</h3>
      Chuyển đổi 1 chạm giữa <b>Localhost</b> (bảo mật nội bộ) và <b>TryCloudflare HTTPS</b> để xem nhanh trên điện thoại hoặc gửi link cho ban giám đốc.
    </td>
    <td width="50%" valign="top">
      <h3>🚀 Zero-CDN &amp; Tự Động Lưu Tại D:\TaxRadar</h3>
      Giao diện cPanel thuần HTML/CSS/JS nhúng sẵn không phụ thuộc CDN ngoài, mở tức thì trong <code>0.05s</code>; dữ liệu SQLite lưu gọn gàng, an toàn tại <code>D:\TaxRadar\</code>.
    </td>
  </tr>
</table>

---

## 📅 4 Chế Độ Lọc Thời Gian Thông Minh

Ngay trên thanh công cụ Topbar, bạn có thể chọn phạm vi quét phù hợp với nhịp làm việc thực tế:

| Chế độ quét | Phạm vi ghi nhận | Tình huống sử dụng |
| :--- | :--- | :--- |
| **`📅 Hôm nay (Thông minh)`** *(Mặc định)* | Văn bản đăng đúng ngày hôm nay **+** tự động bắt công văn mới xuất hiện lần đầu hôm nay có ngày ký trong 3 ngày cùng tháng | Mở máy quét mỗi sáng — không bị rác tháng cũ, không bị lọt công văn ký trước 1–2 ngày mới đăng |
| **`⚡ 7 ngày gần nhất`** | Toàn bộ văn bản trong vòng 7 ngày gần nhất | Sáng Thứ 2 quét bù sau cuối tuần hoặc sau kỳ nghỉ lễ |
| **`📆 Trong tháng này`** | Toàn bộ văn bản ban hành trong tháng hiện tại (`MM/YYYY`) | Tổng hợp toàn bộ văn bản trong tháng, **chặn 100% bài từ tháng trước** |
| **`🌐 Tất cả`** | Không giới hạn mốc ngày | Rà soát sâu toàn bộ trang nguồn |

> [!NOTE]
> Bảng danh sách cảnh báo đi kèm nút **`🧹 Dọn tháng cũ`** giúp dọn sạch toàn bộ thông báo từ các tháng trước chỉ với 1 lần bấm.

---

## 🏛️ 8 Nguồn Giám Sát Chính Thống

| # | Nguồn dữ liệu | Phân loại | Địa chỉ theo dõi |
| :---: | :--- | :--- | :--- |
| 1 | **Chính Phủ — Dự thảo Online** | Cơ quan Nhà nước | [chinhphu.vn/du-thao-vbqppl](https://chinhphu.vn/du-thao-vbqppl) |
| 2 | **Bộ Tài Chính — Cổng TTĐT & Dự thảo** | Cơ quan Nhà nước | [mof.gov.vn/.../dtvb](https://mof.gov.vn/webcenter/portal/btc/r/cd/dtvb) |
| 3 | **Tổng Cục Thuế — Văn bản & Tin mới** | Cơ quan Thuế | [gdt.gov.vn/.../documents](https://www.gdt.gov.vn/wps/portal/home/documents) |
| 4 | **VCCI — Dự thảo Pháp luật Doanh nghiệp** | Hiệp hội / VCCI | [vibonline.com.vn/du-thao](https://vibonline.com.vn/du-thao) |
| 5 | **LuatVietnam — Văn bản Thuế & Kế toán** | Nền tảng Pháp lý | [luatvietnam.vn](https://luatvietnam.vn/thue-phi-le-phi-15-f1.html) |
| 6 | **Thư Viện Pháp Luật — Thuế & Lệ phí** | Nền tảng Pháp lý | [thuvienphapluat.vn](https://thuvienphapluat.vn/van-ban-moi/van-ban-thue-phi-le-phi) |
| 7 | **Thời báo Tài chính Việt Nam — Thuế** | Báo chí / Phân tích | [thoibaotaichinhvietnam.vn](https://thoibaotaichinhvietnam.vn/thue-hai-quan) |
| 8 | **KPMG Vietnam — Tax & Business Insights** | Big4 / Quản trị | [kpmg.com/vn](https://kpmg.com/vn/vi/home/insights.html) |

*(Hỗ trợ thêm mới nguồn tùy chỉnh, sửa từ khóa riêng cho từng nguồn và quét lẻ từng cơ quan).*

---

## 🧭 Kiến Trúc Hệ Thống

```mermaid
flowchart LR
    S["🏛️ 8 Cổng Thông Tin<br/>Thuế & Pháp Luật"] --> E["⚡ Parallel Engine<br/>(6 Workers ThreadPool)"]
    E --> P["📅 Smart Date Extractor<br/>(ISO YYYY-MM-DD)"]
    P --> F{"🎯 Bộ Lọc 4 Chế Độ<br/>Today / 7d / Month / All"}
    F -->|Đạt chuẩn| D["🛡️ Multi-Layer<br/>Deduplication"]
    F -->|Bài cũ / Ngoài phạm vi| X["🚫 Bỏ qua"]
    D --> DB[("🗄️ SQLite DB<br/>D:/TaxRadar/tax_radar_data.db")]
    DB --> UI["🖥️ cPanel Web Dashboard<br/>http://127.0.0.1:5055"]
    UI -.->|Tùy chọn 1-click| CF["🌐 TryCloudflare<br/>Public HTTPS Tunnel"]
```

---

## 💻 Dành Cho Developer

<details>
<summary><b>▶️ Chạy từ mã nguồn & Tự đóng gói file .EXE (Bấm để mở rộng)</b></summary>

### 1. Chạy môi trường phát triển (Local Dev)
Yêu cầu **Python 3.10+**. Clone dự án và chạy:

```bash
git clone https://github.com/nguyenquiho/ATaxRada.git
cd ATaxRada
run_local.bat
```
*Script tự động tạo `.venv`, cài gói trong `requirements.txt` và khởi chạy server tại `http://127.0.0.1:5055`.*

### 2. Đóng gói file `ATaxRadar.exe` độc lập (kèm Icon Chim Hạc)
```bash
build_exe.bat
```
File hoàn chỉnh sẽ xuất ra tại `dist/ATaxRadar.exe`.

### 3. Cấu trúc thư mục dự án
```text
ATaxRada/
├── app.py                  # Core Flask Backend + Parallel Scraper + Smart Date Engine + Embedded UI
├── requirements.txt        # Thư viện Python (Flask, Requests, BeautifulSoup4, Urllib3)
├── run_local.bat           # Khởi chạy nhanh môi trường dev (.venv)
├── build_exe.bat           # Script đóng gói PyInstaller (--onefile --icon=app_icon.ico)
├── CaiDat_TaxRadar.bat     # Script cài đặt 1-click vào D:\TaxRadar
├── app_icon.ico / .png     # Biểu tượng Chim Hạc Văn Lang đa độ phân giải
├── docs/banner.svg         # Hero Banner giao diện GitHub
├── CHANGELOG.md            # Nhật ký phiên bản
└── dist/
    ├── ATaxRadar.exe       # File thực thi Windows 64-bit sẵn sàng tải về
    └── README.md           # Hướng dẫn tải nhanh trong thư mục dist
```

</details>

---

## ❓ Câu Hỏi Thường Gặp (FAQ)

<details>
<summary><b>1. Windows SmartScreen báo cảnh báo màu xanh khi mở lần đầu?</b></summary>

Do `ATaxRadar.exe` là phần mềm mã nguồn mở tự biên dịch bằng PyInstaller và chưa mua chứng chỉ ký số thương mại của Microsoft. Bạn chỉ cần chọn **`More info` (Thông tin thêm) → `Run anyway` (Vẫn chạy)**. Toàn bộ mã nguồn công khai minh bạch tại [app.py](app.py).

</details>

<details>
<summary><b>2. Cơ sở dữ liệu (Database) sau khi quét được lưu ở đâu?</b></summary>

Toàn bộ dữ liệu cảnh báo, nguồn theo dõi và lịch sử so sánh được lưu cục bộ tại:
- **`D:\TaxRadar\tax_radar_data.db`** *(tự động chuyển sang `C:\TaxRadar\tax_radar_data.db` nếu máy không có ổ D)*.

</details>

<details>
<summary><b>3. Khi tải bản ATaxRadar.exe mới về ghi đè có bị mất dữ liệu cũ không?</b></summary>

**Không.** Phần mềm chỉ cập nhật file thực thi `ATaxRadar.exe`, giữ nguyên toàn bộ cơ sở dữ liệu `tax_radar_data.db` hiện có và tự động nâng cấp cấu trúc bảng (migration) khi khởi động.

</details>

---

<div align="center">

<p>
  Phát triển với ❤️ bởi <a href="https://github.com/nguyenquiho"><strong>Qui Ho Nguyen</strong></a> • Phát hành theo <a href="LICENSE">MIT License</a> • <a href="CHANGELOG.md">Changelog</a>
</p>

<p>
  <sub>Nếu thấy hữu ích cho công việc Kế toán &amp; Thuế, hãy tặng dự án một ⭐ <strong>Star</strong> trên GitHub!</sub>
</p>

</div>
