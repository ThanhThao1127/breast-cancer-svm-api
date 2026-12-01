from pathlib import Path
import json
import joblib
import numpy as np
import os
import uuid
import psycopg2
from psycopg2.extras import Json
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from fastapi import Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates


# 1. Xác định đường dẫn đến thư mục gốc của dự án

BASE_DIR = Path(__file__).resolve().parents[1]

MODEL_PATH = BASE_DIR / "artifacts/breast_cancer_svm.joblib"
META_PATH = BASE_DIR / "artifacts/metadata.json"


# ============================================================
# 2. Nạp mô hình và metadata
# ============================================================

model = joblib.load(MODEL_PATH)

metadata = json.loads(
    META_PATH.read_text(encoding="utf-8")
)


# ============================================================
# 3. Khởi tạo FastAPI
# ============================================================

app = FastAPI(
    title="Breast Cancer SVM API",
    version=metadata["model_version"],
    description="Educational demonstration only"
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
def get_db_connection():
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise RuntimeError("Chưa cấu hình DATABASE_URL")

    return psycopg2.connect(database_url)


def init_db():
    conn = get_db_connection()

    try:
        with conn.cursor() as cur:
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
                    features JSONB NOT NULL
                )
            """)

        conn.commit()
    finally:
        conn.close()
@app.on_event("startup")
def startup_event():
    init_db()
# ============================================================
# 4. Mô hình dữ liệu đầu vào
# ============================================================

class PredictionRequest(BaseModel):
    features: dict[str, float] = Field(
        ...,
        description="Exactly 30 named numeric features"
    )


# ============================================================
# 5. Mô hình dữ liệu đầu ra
# ============================================================

class PredictionResponse(BaseModel):
    predicted_class: int
    predicted_label: str
    probability_malignant: float
    probability_benign: float
    model_version: str
    warning: str


# ============================================================
# 6. Kiểm tra 30 đặc trưng và tạo vector đầu vào
# ============================================================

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


# ============================================================
# 7. GET /
# ============================================================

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
        "predict.html",
        {"request": request}
    )
@app.post("/predict", response_model=PredictionResponse)
def predict(payload: PredictionRequest):
    x = build_vector(payload)

    predicted_class = int(model.predict(x)[0])
    probabilities = model.predict_proba(x)[0]

    classes = list(model.named_steps["svc"].classes_)
    p = {int(c): float(v) for c, v in zip(classes, probabilities)}

    result = PredictionResponse(
        predicted_class=predicted_class,
        predicted_label=metadata["class_mapping"][str(predicted_class)],
        probability_malignant=p[0],
        probability_benign=p[1],
        model_version=metadata["model_version"],
        warning=metadata["warning"]
    )

    prediction_code = "BC-" + uuid.uuid4().hex[:8].upper()

    conn = get_db_connection()

    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO prediction_history (
                    prediction_code,
                    predicted_class,
                    predicted_label,
                    probability_malignant,
                    probability_benign,
                    model_version,
                    features
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (
                prediction_code,
                result.predicted_class,
                result.predicted_label,
                result.probability_malignant,
                result.probability_benign,
                result.model_version,
                Json(payload.features)
            ))

        conn.commit()

    except Exception as e:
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
                ORDER BY created_at DESC
            """)

            rows = cur.fetchall()

    finally:
        conn.close()

    history_records = []

    for row in rows:
        history_records.append({
            "prediction_code": row[0],
            "created_at": row[1],
            "predicted_class": row[2],
            "predicted_label": row[3],
            "probability_malignant": row[4],
            "probability_benign": row[5],
            "model_version": row[6]
        })

    total_predictions = len(history_records)
    benign_count = sum(
        1 for item in history_records
        if item["predicted_class"] == 1
    )
    malignant_count = sum(
        1 for item in history_records
        if item["predicted_class"] == 0
    )

    return templates.TemplateResponse(
        "history.html",
        {
            "request": request,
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
# ============================================================
# 8. GET /health
# ============================================================

@app.get("/health")
def health():
    return {
        "status": "ok",
        "model_loaded": model is not None,
        "model_version": metadata["model_version"]
    }


# ============================================================
# 9. GET /metadata
# ============================================================

@app.get("/metadata")
def get_metadata():
    return metadata


# ============================================================
# 10. POST /predict
# ============================================================

@app.post(
    "/predict",
    response_model=PredictionResponse
)
def predict(payload: PredictionRequest):

    # Kiểm tra dữ liệu và tạo vector
    x = build_vector(payload)


    # Dự đoán lớp
    predicted_class = int(
        model.predict(x)[0]
    )

    # Lấy xác suất của hai lớp
    probabilities = model.predict_proba(x)[0]

    # Lấy danh sách class của SVM
    classes = list(
        model.named_steps["svc"].classes_
    )

    # Ghép class với xác suất tương ứng
    p = {
        int(c): float(v)
        for c, v in zip(classes, probabilities)
    }

    # Trả kết quả
    return PredictionResponse(
        predicted_class=predicted_class,
        predicted_label=metadata["class_mapping"][
            str(predicted_class)
        ],
        probability_malignant=p[0],
        probability_benign=p[1],
        model_version=metadata["model_version"],
        warning=metadata["warning"]
    )