# Office 365 SharePoint PowerPoint Downloader

[English](README.md) | **Tiếng Việt**

CLI Python chụp mọi slide của bài thuyết trình PowerPoint trên SharePoint và ghép thành một file PDF duy nhất — không cần quyền chỉnh sửa trên SharePoint.

<!-- TODO(demo): add screenshot/GIF of a capture run (progress bar + resulting PDF) here -->

## Tính năng

- **Chụp tự động** — điều khiển Chrome qua Selenium, mở bài thuyết trình và chụp từng slide ở độ phân giải cao.
- **Nhận diện slide cuối thông minh** — băm ảnh cảm nhận (perceptual hashing) để phát hiện slide cuối và bỏ qua khung hình trùng.
- **Hiểu hiệu ứng chuyển cảnh** — chờ chuyển cảnh và DOM ổn định thay vì chờ cố định.
- **Tái sử dụng phiên đăng nhập** — gắn vào profile Chrome sẵn có, không phải đăng nhập Microsoft 365 nhiều lần.
- **Chịu lỗi tốt** — exception có kiểu rõ ràng, thử lại với backoff luỹ thừa, log debug và dump mã nguồn trang khi lỗi.
- **Cấu hình linh hoạt** — cờ CLI, file cấu hình JSON, profile lưu sẵn và biến môi trường.

## Công nghệ

Python 3.7+ · Selenium 4 · Pillow · imagehash · tqdm · ReportLab

## Bắt đầu

Yêu cầu: Python 3.7+, Google Chrome (ChromeDriver do Selenium quản lý).

```bash
git clone https://github.com/thang1834/Office365-SharePoint-PowerPoint-Downloader.git
cd Office365-SharePoint-PowerPoint-Downloader
pip install -r requirements.txt
python main.py "https://yourcompany.sharepoint.com/sites/team/presentation.pptx"
```

Slide được ghi vào `slides/` dưới dạng `slide_001.png`, `slide_002.png`, … kèm file `presentation.pdf` đã ghép.

Các tuỳ chọn thường dùng:

```bash
python main.py "<URL>" -o my_presentation          # custom output folder
python main.py "<URL>" --headless                  # no browser window
python main.py "<URL>" --window-width 2560 --window-height 1440 --pdf-resolution 150
python main.py "<URL>" -c config.json              # JSON config (see config.example.json)
python main.py "<URL>" --no-profile                # manual login instead of Chrome profile
python main.py "<URL>" --debug                     # verbose logs
```

> Dùng profile Chrome yêu cầu đóng hoàn toàn Chrome trước, nếu không profile sẽ bị khoá.

## Kiến trúc

```
main.py                  # CLI entry point
src/
├── browser.py           # Chrome/WebDriver setup and profile handling
├── capture.py           # Slide navigation and screenshot loop
├── config.py            # Configuration dataclasses (CLI / JSON / env)
├── image_utils.py       # Perceptual-hash and pixel comparison
├── image_cache.py       # LRU cache for captured frames
├── image_validator.py   # Frame validation
├── pdf_generator.py     # PDF assembly with ReportLab
├── exceptions.py        # Typed error hierarchy
└── utils.py             # Shared helpers
```

Vòng lặp chụp chuyển slide tiếp theo, chờ trang ổn định, băm từng khung hình để phát hiện thay đổi và slide cuối, rồi chuyển các khung hình cho bộ tạo PDF. Bộ nhớ được giới hạn bằng cache ảnh LRU.

## Hạn chế

- Hiệu ứng animation phức tạp có thể không chụp hoàn hảo.
- Kết quả tốt nhất ở 1920×1080 trở lên, với kết nối ổn định.
- Một số tenant SharePoint có thể yêu cầu thêm bước xác thực.

## Giấy phép

MIT — xem [`LICENSE`](LICENSE).

> Dùng cho mục đích học tập và cá nhân. Tôn trọng điều khoản dịch vụ của Microsoft, chính sách của tổ chức bạn và bản quyền nội dung bài thuyết trình. Chỉ chụp những bài thuyết trình bạn được phép truy cập.

## Tác giả

**Thang Duc Nguyen** — [github.com/thang1834](https://github.com/thang1834)
