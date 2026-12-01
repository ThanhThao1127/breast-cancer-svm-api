# BreastCare – Hệ thống tìm hiểu và dự đoán ung thư vú bằng SVM

## 1. Giới thiệu dự án

**BreastCare** là ứng dụng web được xây dựng nhằm cung cấp kiến thức về ung thư vú và minh họa việc ứng dụng Machine Learning trong bài toán phân loại dữ liệu ung thư vú.

Dự án sử dụng thuật toán Support Vector Machine (SVM) để phân loại dữ liệu thành hai nhóm:
- **Malignant:** Ác tính.
- **Benign:** Lành tính.

Ứng dụng được xây dựng với mục đích học tập và nghiên cứu, không thay thế cho việc chẩn đoán hoặc tư vấn y tế chuyên môn.

## 2. Công nghệ sử dụng

| Công nghệ | Chức năng |
|---|---|
| Python | Ngôn ngữ lập trình chính |
| FastAPI | Xây dựng Backend và API |
| HTML | Xây dựng cấu trúc giao diện |
| CSS | Thiết kế giao diện |
| JavaScript | Xử lý các tương tác trên trang web |
| Scikit-learn | Huấn luyện và sử dụng mô hình SVM |
| Joblib | Lưu và tải mô hình Machine Learning |
| NumPy | Xử lý dữ liệu số |
| Jinja2 | Hiển thị giao diện HTML |

## 3. Cấu trúc thư mục dự án

```text
breast-cancer-svm-api/
│
├── app/
│   └── main.py
│
├── artifacts/
│   ├── breast_cancer_svm.joblib
│   └── metadata.json
│
├── scripts/
│   └── train.py
│
├── static/
│   ├── style.css
│   └── script.js
│
├── templates/
│   ├── login.html
│   ├── register.html
│   ├── forgot_password.html
│   ├── dashboard.html
│   ├── overview.html
│   ├── predict.html
│   ├── history.html
│   ├── chatbot.html
│   └── account.html
│
├── requirements.txt
└── README.md
```

## 4. Chức năng các thành phần

### 4.1. Thư mục app

- **main.py:** File chính của Backend, khởi tạo FastAPI, tải mô hình SVM, kiểm tra dữ liệu đầu vào và xử lý yêu cầu dự đoán.

### 4.2. Thư mục artifacts

- **breast_cancer_svm.joblib:** File chứa mô hình SVM đã được huấn luyện.
- **metadata.json:** Lưu thông tin về phiên bản mô hình, danh sách đặc trưng, ánh xạ nhãn và cảnh báo sử dụng.

### 4.3. Thư mục scripts

- **train.py:** Chứa mã nguồn huấn luyện mô hình Machine Learning.

### 4.4. Thư mục static

- **style.css:** Chứa các quy tắc định dạng và thiết kế giao diện website.
- **script.js:** Xử lý các tương tác trên giao diện như đăng nhập demo, kiểm tra thông tin đăng ký và hoạt động của chatbot.

### 4.5. Thư mục templates

| File | Chức năng |
|---|---|
| login.html | Giao diện đăng nhập |
| register.html | Giao diện đăng ký tài khoản |
| forgot_password.html | Giao diện quên mật khẩu |
| dashboard.html | Trang chủ |
| overview.html | Trang tổng quan kiến thức về ung thư vú |
| predict.html | Giao diện nhập dữ liệu và thực hiện dự đoán SVM |
| history.html | Giao diện lịch sử dự đoán |
| chatbot.html | Giao diện trợ lý hỏi đáp |
| account.html | Giao diện quản lý tài khoản |

## 5. Mô hình Machine Learning

Dự án sử dụng thuật toán **Support Vector Machine (SVM)** với hàm nhân RBF để thực hiện bài toán phân loại nhị phân.

Mô hình nhận dữ liệu đầu vào gồm 30 đặc trưng liên quan đến đặc điểm của khối u và trả về:
- Nhãn phân loại dự đoán.
- Xác suất dự đoán thuộc nhóm ác tính.
- Xác suất dự đoán thuộc nhóm lành tính.

Dữ liệu đầu vào được kiểm tra trước khi đưa vào mô hình nhằm đảm bảo đủ 30 đặc trưng, đúng định dạng số và không chứa giá trị không hợp lệ.

## 6. Hướng dẫn cài đặt và chạy dự án

### Bước 1. Tạo môi trường ảo

```bash
python -m venv venv
```

### Bước 2. Kích hoạt môi trường ảo

Trên Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### Bước 3. Cài đặt thư viện

```bash
pip install -r requirements.txt
```

### Bước 4. Khởi chạy ứng dụng

```bash
uvicorn app.main:app --reload --port 8002
```

### Bước 5. Truy cập ứng dụng

Mở trình duyệt và truy cập:

```text
http://127.0.0.1:8002
```

Có thể truy cập tài liệu API tại:

```text
http://127.0.0.1:8002/docs
```

## 7. Lưu ý

- Dự án được xây dựng phục vụ mục đích học tập và nghiên cứu.
- Kết quả dự đoán của mô hình không phải là kết luận chẩn đoán y tế.
- Một số chức năng như đăng ký tài khoản và lưu lịch sử dự đoán hiện đang ở giai đoạn giao diện hoặc chưa được kết nối cơ sở dữ liệu.