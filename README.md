## Giữa Kỳ — Xử lý dữ liệu & phân tích (Python)

Dự án phục vụ bài **Giữa Kỳ**: thu thập/tiền xử lý dữ liệu, phân tích và trực quan hóa bằng Python (Notebook).

## Yêu cầu môi trường

- Python 3.x
- Các thư viện trong `requirements.txt`:
  - `pandas`, `numpy`
  - `matplotlib`, `seaborn`
  - `scikit-learn`
  - `jupyter`, `ipykernel`
  - `playwright`, `playwright-stealth` (nếu notebook/script có phần crawl)

## Cấu trúc thư mục

- **`raw_data/`**: dữ liệu thô (đầu vào)
- **`clean_data/`**: dữ liệu sau khi làm sạch/chuẩn hóa (đầu ra trung gian)
- **`Notebooks/`**: các file Jupyter Notebook để chạy bài
- **`.venv/`**: môi trường ảo (không bắt buộc commit)

## Cài đặt & chạy

### 1) Tạo môi trường ảo (khuyến nghị)

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 2) Cài thư viện

```bash
pip install -r requirements.txt
```

Nếu có dùng Playwright lần đầu, cài thêm browser:

```bash
python -m playwright install
```

### 3) Chạy Notebook

Tại thư mục gốc dự án:

```bash
jupyter notebook
```

Sau đó mở các notebook trong `Notebooks/` và chạy lần lượt các cell.

## Quy ước dữ liệu (gợi ý)

- Dữ liệu đầu vào đặt trong `raw_data/`
- Sau khi làm sạch, lưu kết quả vào `clean_data/`
- Notebook nên đọc/ghi theo đường dẫn tương đối để chạy được trên máy khác

## Ghi chú

- Nếu gặp lỗi không chạy được kernel trong Jupyter, hãy chọn đúng interpreter từ `.venv` hoặc chạy:

```bash
python -m ipykernel install --user --name ".venv" --display-name "Python (.venv)"
```

## Tác giả

- Họ tên: Trương Lê Gia Ân
- Lớp/MSSV: 102230279102230279
