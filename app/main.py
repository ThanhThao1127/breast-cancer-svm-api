from pathlib import Path
import json
import joblib
import numpy as np
import os
import uuid
import psycopg2
import hashlib
import hmac
import secrets
from fastapi import FastAPI, HTTPException, Request
from starlette.middleware.sessions import SessionMiddleware
from psycopg2.extras import Json
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from fastapi import Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from zoneinfo import ZoneInfo
from fastapi.responses import RedirectResponse
# 1. Xác định đường dẫn đến thư mục gốc của dự án

BASE_DIR = Path(__file__).resolve().parents[1]

MODEL_PATH = BASE_DIR / "artifacts/breast_cancer_svm.joblib"
META_PATH = BASE_DIR / "artifacts/metadata.json"



# 2. Nạp mô hình và metadata
model = joblib.load(MODEL_PATH)

metadata = json.loads(
    META_PATH.read_text(encoding="utf-8")
)

# 3. Khởi tạo FastAPI

app = FastAPI(
    title="Breast Cancer SVM API",
    version=metadata["model_version"],
    description="Educational demonstration only"
)
# Cấu hình phiên đăng nhập
SESSION_SECRET = os.getenv(
    "SESSION_SECRET",
    "development-secret-key-change-before-deploy"
)

COOKIE_SECURE = os.getenv(
    "COOKIE_SECURE", "false"
).lower() == "true"

app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET,
    same_site="lax",
    https_only=COOKIE_SECURE,
    max_age=60 * 60 * 24
)
# Cấu hình thư mục giao diện
app.mount(
    "/static",
    StaticFiles(directory=BASE_DIR / "static"),
    name="static"
)

templates = Jinja2Templates(
    directory=BASE_DIR / "templates"
)
# Kiểm tra trạng thái đăng nhập
def require_login(request: Request):
    if not request.session.get("user_id"):
        return RedirectResponse(url="/", status_code=303)

    return None
def get_db_connection():
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise RuntimeError("Chưa cấu hình DATABASE_URL")

    return psycopg2.connect(database_url)


def init_db():
    conn = get_db_connection()

    try:
        with conn.cursor() as cur:

            # Tạo bảng tài khoản
            cur.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id BIGSERIAL PRIMARY KEY,
                    username VARCHAR(50) NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Không cho phép trùng tên đăng nhập
            cur.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS
                idx_users_username_lower
                ON users (LOWER(username))
            """)

            # Tạo bảng lịch sử dự đoán
            cur.execute("""
                CREATE TABLE IF NOT EXISTS prediction_history (
                    id BIGSERIAL PRIMARY KEY,
                    prediction_code VARCHAR(30) UNIQUE NOT NULL,
                    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
                    predicted_class INTEGER NOT NULL,
                    predicted_label TEXT NOT NULL,
                    probability_malignant DOUBLE PRECISION NOT NULL,
                    probability_benign DOUBLE PRECISION NOT NULL,
                    model_version TEXT,
                    features JSONB NOT NULL,
                    user_id BIGINT REFERENCES users(id) ON DELETE SET NULL
                )
            """)

            # Bổ sung user_id nếu bảng lịch sử đã tồn tại từ trước
            cur.execute("""
                ALTER TABLE prediction_history
                ADD COLUMN IF NOT EXISTS user_id BIGINT
                REFERENCES users(id) ON DELETE SET NULL
            """)

        conn.commit()

    finally:
        conn.close()
@app.on_event("startup")
def startup_event():
    init_db()


# ĐĂNG KÝ VÀ ĐĂNG NHẬP

class AuthRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=6, max_length=128)


# Băm mật khẩu bằng PBKDF2
def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt),
        310000
    )

    return (
        f"pbkdf2_sha256$310000${salt}$"
        f"{password_hash.hex()}"
    )


# Kiểm tra mật khẩu
def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algorithm, iterations, salt, expected_hash = stored_hash.split("$")

        if algorithm != "pbkdf2_sha256":
            return False

        actual_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt),
            int(iterations)
        )

        return hmac.compare_digest(
            actual_hash.hex(),
            expected_hash
        )

    except (ValueError, TypeError):
        return False


# API ĐĂNG KÝ
@app.post("/api/register")
def register_account(payload: AuthRequest):

    username = payload.username.strip()

    if len(username) < 3:
        raise HTTPException(
            status_code=400,
            detail="Tên đăng nhập phải có ít nhất 3 ký tự."
        )

    conn = get_db_connection()

    try:
        with conn.cursor() as cur:

            cur.execute("""
                SELECT id
                FROM users
                WHERE LOWER(username) = LOWER(%s)
            """, (username,))

            if cur.fetchone():
                raise HTTPException(
                    status_code=409,
                    detail="Tên đăng nhập đã tồn tại."
                )

            password_hash = hash_password(payload.password)

            cur.execute("""
                INSERT INTO users (username, password_hash)
                VALUES (%s, %s)
            """, (username, password_hash))

        conn.commit()

        return {
            "message": "Đăng ký tài khoản thành công!"
        }

    except HTTPException:
        conn.rollback()
        raise

    except Exception:
        conn.rollback()
        raise HTTPException(
            status_code=500,
            detail="Không thể tạo tài khoản."
        )

    finally:
        conn.close()


# API ĐĂNG NHẬP
@app.post("/api/login")
def login_account(
    payload: AuthRequest,
    request: Request
):

    username = payload.username.strip()

    conn = get_db_connection()

    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id, username, password_hash
                FROM users
                WHERE LOWER(username) = LOWER(%s)
            """, (username,))

            user = cur.fetchone()

    finally:
        conn.close()

    if not user or not verify_password(
        payload.password,
        user[2]
    ):
        raise HTTPException(
            status_code=401,
            detail="Tên đăng nhập hoặc mật khẩu không đúng."
        )

    request.session.clear()

    request.session["user_id"] = user[0]
    request.session["username"] = user[1]

    return {
        "message": "Đăng nhập thành công!",
        "username": user[1]
    }


# API ĐĂNG XUẤT
@app.post("/api/logout")
def logout_account(request: Request):

    request.session.clear()

    return {
        "message": "Đăng xuất thành công!"
    }
@app.get("/logout")
def logout_page(request: Request):
    request.session.clear()

    return RedirectResponse(
        url="/",
        status_code=303
    )
# 4. Mô hình dữ liệu đầu vào


class PredictionRequest(BaseModel):
    features: dict[str, float] = Field(
        ...,
        description="Exactly 30 named numeric features"
    )

# 5. Mô hình dữ liệu đầu ra

class PredictionResponse(BaseModel):
    predicted_class: int
    predicted_label: str
    probability_malignant: float
    probability_benign: float
    model_version: str
    warning: str


# 6. Kiểm tra 30 đặc trưng và tạo vector đầu vào

def build_vector(payload: PredictionRequest) -> np.ndarray:

    # Lấy đúng thứ tự 30 đặc trưng từ metadata
    expected = metadata["feature_names"]

    # Các trường mà người dùng gửi lên
    received = set(payload.features)

    # Tìm trường bị thiếu
    missing = sorted(
        set(expected) - received
    )

    # Tìm trường gửi dư
    extra = sorted(
        received - set(expected)
    )

    # Nếu thiếu hoặc dư trường thì báo lỗi 422
    if missing or extra:
        raise HTTPException(
            status_code=422,
            detail={
                "missing": missing,
                "extra": extra
            }
        )

    # Tạo vector theo đúng thứ tự mà mô hình yêu cầu
    values = np.array(
        [[payload.features[name] for name in expected]],
        dtype=float
    )

    # Kiểm tra NaN, vô cực,...
    if not np.isfinite(values).all():
        raise HTTPException(
            status_code=422,
            detail="Features must be finite numbers"
        )

    # Kiểm tra giá trị âm
    if (values < 0).any():
        raise HTTPException(
            status_code=422,
            detail="Các giá trị đặc trưng không được là số âm."
        )

    # Kiểm tra giá trị quá lớn, bất thường
    if np.abs(values).max() > 10000:
        raise HTTPException(
            status_code=422,
            detail="Features contain biologically invalid values"
        )

    return values

# 7. GET /

@app.get("/", response_class=HTMLResponse)
def root(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={}
    )
@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="register.html",
        context={}
    )
@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request):

    redirect = require_login(request)
    if redirect:
        return redirect

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={}
    )
@app.get("/forgot-password", response_class=HTMLResponse)
def forgot_password(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="forgot_password.html",
        context={}
    )
@app.get("/overview", response_class=HTMLResponse)
def overview(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="overview.html",
        context={}
    )
@app.get("/predict", response_class=HTMLResponse)
def predict_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="predict.html",
        context={}
    )
@app.post("/predict", response_model=PredictionResponse)
def predict(payload: PredictionRequest, request: Request):

    # Lấy ID tài khoản đang đăng nhập
    user_id = request.session.get("user_id")

    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Vui lòng đăng nhập để thực hiện dự đoán."
        )

    # Kiểm tra và tạo vector đầu vào
    x = build_vector(payload)

    # Dự đoán bằng mô hình SVM
    predicted_class = int(model.predict(x)[0])
    probabilities = model.predict_proba(x)[0]

    classes = list(model.named_steps["svc"].classes_)

    p = {
        int(c): float(v)
        for c, v in zip(classes, probabilities)
    }

    # Tạo kết quả dự đoán
    result = PredictionResponse(
        predicted_class=predicted_class,
        predicted_label=metadata["class_mapping"][str(predicted_class)],
        probability_malignant=p[0],
        probability_benign=p[1],
        model_version=metadata["model_version"],
        warning=metadata["warning"]
    )

    # Tạo mã dự đoán
    prediction_code = "BC-" + uuid.uuid4().hex[:8].upper()

    # Lưu lịch sử vào PostgreSQL
    conn = get_db_connection()

    try:
        with conn.cursor() as cur:

            cur.execute("""
                INSERT INTO prediction_history (
                    prediction_code,
                    user_id,
                    predicted_class,
                    predicted_label,
                    probability_malignant,
                    probability_benign,
                    model_version,
                    features
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                prediction_code,
                user_id,
                result.predicted_class,
                result.predicted_label,
                result.probability_malignant,
                result.probability_benign,
                result.model_version,
                Json(payload.features)
            ))

        conn.commit()

    except Exception:
        conn.rollback()

        raise HTTPException(
            status_code=500,
            detail="Không thể lưu lịch sử dự đoán vào cơ sở dữ liệu."
        )

    finally:
        conn.close()

    return result
@app.get("/history", response_class=HTMLResponse)
def history(request: Request):

    # Kiểm tra tài khoản đăng nhập
    user_id = request.session.get("user_id")

    if not user_id:
        return RedirectResponse(
            url="/",
            status_code=303
        )

    conn = get_db_connection()

    try:
        with conn.cursor() as cur:

            # Chỉ lấy lịch sử của tài khoản hiện tại
            cur.execute("""
                SELECT
                    prediction_code,
                    created_at,
                    predicted_class,
                    predicted_label,
                    probability_malignant,
                    probability_benign,
                    model_version
                FROM prediction_history
                WHERE user_id = %s
                ORDER BY created_at DESC
            """, (user_id,))

            rows = cur.fetchall()

    finally:
        conn.close()

    # Xử lý dữ liệu lịch sử
    history_records = []

    for row in rows:
        history_records.append({
            "prediction_code": row[0],
            "created_at": row[1].astimezone(
                ZoneInfo("Asia/Ho_Chi_Minh")
            ),
            "predicted_class": row[2],
            "predicted_label": row[3],
            "probability_malignant": row[4],
            "probability_benign": row[5],
            "model_version": row[6]
        })

    # Thống kê lịch sử
    total_predictions = len(history_records)

    benign_count = sum(
        1 for item in history_records
        if item["predicted_class"] == 1
    )

    malignant_count = sum(
        1 for item in history_records
        if item["predicted_class"] == 0
    )

    # Hiển thị giao diện lịch sử
    return templates.TemplateResponse(
        request=request,
        name="history.html",
        context={
            "history_records": history_records,
            "total_predictions": total_predictions,
            "benign_count": benign_count,
            "malignant_count": malignant_count
        }
    )
@app.get("/account", response_class=HTMLResponse)
def account_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="account.html",
        context={}
    )
@app.get("/chatbot", response_class=HTMLResponse)
def chatbot_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="chatbot.html",
        context={}
    )
# 8. GET /health

@app.get("/health")
def health():
    return {
        "status": "ok",
        "model_loaded": model is not None,
        "model_version": metadata["model_version"]
    }

# 9. GET /metadata

@app.get("/metadata")
def get_metadata():
    return metadata
