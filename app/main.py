from pathlib import Path
import inspect
import sys
import json
import joblib
import numpy as np
import os
import uuid
import psycopg2
import hashlib
import hmac
import secrets
import httpx
from fastapi import FastAPI, HTTPException, Request, Depends
from starlette.middleware.sessions import SessionMiddleware
from psycopg2.extras import Json
from pydantic import BaseModel, Field
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

# 1. Xác định đường dẫn đến thư mục gốc của dự án
BASE_DIR = Path(__file__).resolve().parents[1]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from sso_guard import verify_da2

load_dotenv()

MODEL_PATH = BASE_DIR / "artifacts/breast_cancer_svm.joblib"
META_PATH = BASE_DIR / "artifacts/metadata.json"
SSO_BASE_URL = os.getenv("SSO_BASE_URL", "https://central-sso.onrender.com")

# 2. Nạp mô hình và metadata
model = joblib.load(MODEL_PATH)
metadata = json.loads(META_PATH.read_text(encoding="utf-8"))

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
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "true").lower() == "true"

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
templates = Jinja2Templates(directory=BASE_DIR / "templates")


def current_session_user_id(request: Request):
    return request.session.get("user_id")


# Kiểm tra trạng thái đăng nhập
def require_login(request: Request):
    if not current_session_user_id(request):
        return RedirectResponse(url="/dashboard", status_code=303)
    return None


async def get_optional_sso_user(request: Request) -> dict | None:
    """Ưu tiên phiên đăng nhập đã lưu trong SessionMiddleware; nếu chưa có thì thử verify token header."""
    session_user_id = request.session.get("user_id")
    session_username = request.session.get("username")
    if session_user_id is not None or session_username:
        return {
            "user_id": session_user_id,
            "username": session_username,
            "role": request.session.get("role", "user"),
        }

    auth_header = request.headers.get("Authorization") or request.headers.get("X-SSO-Token")
    if not auth_header:
        return None
    try:
        if inspect.iscoroutinefunction(verify_da2):
            result = await verify_da2(request)  # type: ignore[arg-type]
        else:
            result = verify_da2(request)  # type: ignore[arg-type]
        return result if isinstance(result, dict) else None
    except HTTPException:
        return None
    except Exception as exc:
        print("get_optional_sso_user fallback guest da2:", exc)
        return None


async def exchange_sso_token_to_session(request: Request, token: str) -> bool:
    token = (token or "").strip()
    if not token:
        return False

    user_data = None
    for path in ("/api/auth/me", "/auth/me", "/api/me"):
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.get(
                    f"{SSO_BASE_URL}{path}",
                    headers={"Authorization": f"Bearer {token}"},
                )
            if res.status_code == 200:
                payload = res.json()
                user_data = (
                    payload.get("user")
                    if isinstance(payload, dict) and isinstance(payload.get("user"), dict)
                    else payload
                )
                if isinstance(user_data, dict):
                    break
        except Exception as exc:
            print(f"SSO verify error ({path}):", exc)

    if not isinstance(user_data, dict):
        return False

    uid = user_data.get("user_id") or user_data.get("id")
    username = (
        user_data.get("display_name")
        or user_data.get("username")
        or user_data.get("full_name")
    )
    role = user_data.get("role", "user")

    request.session.clear()
    if uid is not None:
        request.session["user_id"] = uid
    if username:
        request.session["username"] = username
    request.session["role"] = role
    request.session["sso_token"] = token
    return True


def get_db_connection():
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("Chưa cấu hình DATABASE_URL")
    return psycopg2.connect(database_url, connect_timeout=5)


def init_db():
    try:
        conn = get_db_connection()
    except Exception as exc:
        print("Không thể kết nối PostgreSQL khi khởi động:", exc)
        return

    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id BIGSERIAL PRIMARY KEY,
                    username VARCHAR(50) NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
                )
            """)
            cur.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS
                idx_users_username_lower
                ON users (LOWER(username))
            """)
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
                    user_id BIGINT
                )
            """)
            cur.execute("""
                ALTER TABLE prediction_history
                ADD COLUMN IF NOT EXISTS user_id BIGINT
            """)
            cur.execute("""
                ALTER TABLE prediction_history
                DROP CONSTRAINT IF EXISTS prediction_history_user_id_fkey
            """)
        conn.commit()
    except Exception as exc:
        conn.rollback()
        print("Lỗi khởi tạo bảng da2:", exc)
    finally:
        conn.close()


@app.on_event("startup")
def startup_event():
    init_db()


# ĐĂNG KÝ VÀ ĐĂNG NHẬP
class AuthRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=6, max_length=128)


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt),
        310000
    )
    return f"pbkdf2_sha256$310000${salt}${password_hash.hex()}"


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
        return hmac.compare_digest(actual_hash.hex(), expected_hash)
    except (ValueError, TypeError):
        return False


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
        return {"message": "Đăng ký tài khoản thành công!"}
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


@app.post("/api/login")
def login_account(payload: AuthRequest, request: Request):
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

    if not user or not verify_password(payload.password, user[2]):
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


@app.post("/api/logout")
def logout_account(request: Request):
    request.session.clear()
    return {"message": "Đăng xuất thành công!"}


@app.post("/api/auth/sso-session")
def create_sso_session(
    request: Request,
    sso_user: dict = Depends(verify_da2)
):
    payload = sso_user.get("user") if isinstance(sso_user, dict) and isinstance(sso_user.get("user"), dict) else sso_user
    uid = payload.get("user_id") or payload.get("id")
    username = (
        payload.get("display_name")
        or payload.get("username")
        or payload.get("full_name")
    )
    auth_header = request.headers.get("Authorization", "")
    token = auth_header.removeprefix("Bearer ").strip() if auth_header.startswith("Bearer ") else None

    request.session.clear()
    if uid is not None:
        request.session["user_id"] = uid
    if username:
        request.session["username"] = username
    request.session["role"] = payload.get("role", "user")
    if token:
        request.session["sso_token"] = token

    return {
        "ok": True,
        "user_id": uid,
        "username": username,
        "role": request.session["role"]
    }


@app.get("/logout")
def logout_page(request: Request):
    request.session.clear()
    return RedirectResponse(url="/dashboard", status_code=303)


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
    guest_mode: bool = False
    db_saved: bool = False


# 6. Kiểm tra 30 đặc trưng và tạo vector đầu vào
def build_vector(payload: PredictionRequest) -> np.ndarray:
    expected = metadata["feature_names"]
    received = set(payload.features)
    missing = sorted(set(expected) - received)
    extra = sorted(received - set(expected))

    if missing or extra:
        raise HTTPException(
            status_code=422,
            detail={
                "missing": missing,
                "extra": extra
            }
        )

    values = np.array(
        [[payload.features[name] for name in expected]],
        dtype=float
    )

    if not np.isfinite(values).all():
        raise HTTPException(
            status_code=422,
            detail="Features must be finite numbers"
        )

    if (values < 0).any():
        raise HTTPException(
            status_code=422,
            detail="Các giá trị đặc trưng không được là số âm."
        )

    if np.abs(values).max() > 10000:
        raise HTTPException(
            status_code=422,
            detail="Features contain biologically invalid values"
        )

    return values


def extract_classes(estimator) -> list[int]:
    if hasattr(estimator, "classes_"):
        return [int(c) for c in estimator.classes_]
    named_steps = getattr(estimator, "named_steps", None)
    if isinstance(named_steps, dict):
        for key in ("svc", "classifier", "clf", "model"):
            step = named_steps.get(key)
            if step is not None and hasattr(step, "classes_"):
                return [int(c) for c in step.classes_]
        for step in reversed(list(named_steps.values())):
            if hasattr(step, "classes_"):
                return [int(c) for c in step.classes_]
    return [0, 1]


# 7. Routes giao diện
@app.get("/", response_class=HTMLResponse)
def root(request: Request):
    return RedirectResponse(url="/dashboard", status_code=303)


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={"guest_mode": not bool(current_session_user_id(request))}
    )


@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="register.html",
        context={}
    )


@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request, sso_token: str | None = None):
    if sso_token:
        ok = await exchange_sso_token_to_session(request, sso_token)
        if ok:
            return RedirectResponse(url="/dashboard", status_code=303)

    is_guest = not bool(current_session_user_id(request))
    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "guest_mode": is_guest,
            "username": request.session.get("username") or "Khách"
        }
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
        context={"guest_mode": not bool(current_session_user_id(request))}
    )


@app.get("/predict", response_class=HTMLResponse)
def predict_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="predict.html",
        context={"guest_mode": not bool(current_session_user_id(request))}
    )


@app.post("/predict", response_model=PredictionResponse)
async def predict(
    payload: PredictionRequest,
    request: Request
):
    sso_user = await get_optional_sso_user(request)
    raw_user_id = (sso_user.get("user_id") if sso_user else None) or current_session_user_id(request)
    is_guest = raw_user_id is None

    x = build_vector(payload)

    try:
        predicted_class = int(model.predict(x)[0])
        probabilities = model.predict_proba(x)[0]
        classes = extract_classes(model)
        p = {int(c): float(v) for c, v in zip(classes, probabilities)}
    except Exception as exc:
        print("Lỗi suy luận SVM da2:", exc)
        raise HTTPException(status_code=500, detail=f"Lỗi mô hình dự đoán: {exc}")

    class_mapping = metadata.get("class_mapping") or {}
    predicted_label = (
        class_mapping.get(str(predicted_class))
        or class_mapping.get(predicted_class)
        or ("Benign" if predicted_class == 1 else "Malignant")
    )

    prob_malignant = float(p.get(0, 0.0))
    prob_benign = float(p.get(1, 0.0))

    db_saved = False
    if not is_guest:
        try:
            db_user_id = int(raw_user_id)
            prediction_code = "BC-" + uuid.uuid4().hex[:8].upper()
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
                        db_user_id,
                        predicted_class,
                        predicted_label,
                        prob_malignant,
                        prob_benign,
                        metadata.get("model_version"),
                        Json(payload.features)
                    ))
                conn.commit()
                db_saved = True
            finally:
                conn.close()
        except Exception as exc:
            print("Lỗi lưu lịch sử dự đoán da2:", exc)

    return PredictionResponse(
        predicted_class=predicted_class,
        predicted_label=predicted_label,
        probability_malignant=prob_malignant,
        probability_benign=prob_benign,
        model_version=metadata["model_version"],
        warning=metadata.get("warning", "Educational demonstration only"),
        guest_mode=is_guest,
        db_saved=db_saved
    )


@app.get("/history", response_class=HTMLResponse)
def history(request: Request):
    user_id = current_session_user_id(request)
    if not user_id:
        return templates.TemplateResponse(
            request=request,
            name="history.html",
            context={
                "guest_mode": True,
                "history_records": [],
                "total_predictions": 0,
                "benign_count": 0,
                "malignant_count": 0
            }
        )

    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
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

    history_records = [
        {
            "prediction_code": row[0],
            "created_at": row[1].astimezone(ZoneInfo("Asia/Ho_Chi_Minh")),
            "predicted_class": row[2],
            "predicted_label": row[3],
            "probability_malignant": row[4],
            "probability_benign": row[5],
            "model_version": row[6]
        }
        for row in rows
    ]

    total_predictions = len(history_records)
    benign_count = sum(1 for item in history_records if item["predicted_class"] == 1)
    malignant_count = sum(1 for item in history_records if item["predicted_class"] == 0)

    return templates.TemplateResponse(
        request=request,
        name="history.html",
        context={
            "guest_mode": False,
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
        context={"guest_mode": not bool(current_session_user_id(request))}
    )


@app.get("/chatbot", response_class=HTMLResponse)
def chatbot_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="chatbot.html",
        context={"guest_mode": not bool(current_session_user_id(request))}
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