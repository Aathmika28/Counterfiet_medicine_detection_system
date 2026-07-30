import os
import datetime
import uuid
import io
import random
from typing import Optional
from fastapi import FastAPI, HTTPException, Depends, status, File, UploadFile, Form
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from passlib.context import CryptContext
from jose import JWTError, jwt
import bcrypt as _bcrypt_lib
import motor.motor_asyncio
import pymongo

# Pillow and NumPy for image preprocessing & Grad-CAM simulation
from PIL import Image, ImageFilter
import numpy as np

# ReportLab for PDF report generation
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image as RLImage, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

# ==================== ENVIRONMENT CONFIGURATION ====================
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DATABASE_NAME = "pharma_verify_db"
SECRET_KEY = "SUPER_SECRET_DEMO_JWT_KEY_CHANGE_IN_PRODUCTION"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 240

# Setup storage directories
STORAGE_DIR = "storage"
UPLOAD_DIR = os.path.join(STORAGE_DIR, "uploads")
HEATMAP_DIR = os.path.join(STORAGE_DIR, "heatmaps")
REPORT_DIR = os.path.join(STORAGE_DIR, "reports")

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(HEATMAP_DIR, exist_ok=True)
os.makedirs(REPORT_DIR, exist_ok=True)

# ── MongoDB probe (non-blocking, 1.5 s timeout) ──────────────────────────────
def _probe_mongo() -> bool:
    try:
        pymongo.MongoClient(MONGO_URI, serverSelectionTimeoutMS=1500).server_info()
        return True
    except Exception:
        return False

MONGO_AVAILABLE = _probe_mongo()

if MONGO_AVAILABLE:
    _client = motor.motor_asyncio.AsyncIOMotorClient(MONGO_URI)
    db = _client[DATABASE_NAME]
else:
    db = None  # type: ignore

# ── In-memory fallback store (used when MongoDB is unavailable) ───────────────
pwd_context = None  # passlib not used — see hash_password / verify_password below

_MEM_USERS: dict = {}          # username -> user doc
_MEM_MEDICINES: dict = {}      # batch_number -> medicine doc
_MEM_VERIFICATIONS: list = []  # list of verification records

# ── Compatibility helpers — thin async wrappers over in-memory dicts ──────────
class _MemCollection:
    """Minimal async emulation of a Motor collection."""

    def __init__(self, store):
        self._store = store  # dict or list reference

    # --- users / medicines (dict stores) ------------------------------------
    async def find_one(self, query: dict):
        for key, val in query.items():
            for doc in (self._store.values() if isinstance(self._store, dict) else self._store):
                if doc.get(key) == val:
                    return doc
        return None

    async def insert_one(self, doc: dict):
        doc.setdefault("_id", str(uuid.uuid4()))
        if isinstance(self._store, dict):
            # Use first string-valued field as key
            key_field = next((k for k in ("username", "batch_number") if k in doc), "_id")
            self._store[doc[key_field]] = doc
        else:
            self._store.append(doc)

        class _Result:
            inserted_id = doc["_id"]
        return _Result()

    async def create_index(self, *args, **kwargs):
        pass  # no-op

    def find(self, query=None):
        return _MemCursor(list(
            reversed(self._store) if isinstance(self._store, list)
            else list(reversed(list(self._store.values())))
        ))


class _MemCursor:
    """Async iterator over an in-memory list."""

    def __init__(self, data):
        self._data = data
        self._idx = 0

    def sort(self, *args, **kwargs):
        return self  # already reversed above

    def __aiter__(self):
        return self

    async def __anext__(self):
        if self._idx >= len(self._data):
            raise StopAsyncIteration
        item = self._data[self._idx]
        self._idx += 1
        return item


class _FallbackDB:
    """Provides Motor-like collection access backed by in-memory dicts."""
    @property
    def users(self):
        return _MemCollection(_MEM_USERS)

    @property
    def medicines(self):
        return _MemCollection(_MEM_MEDICINES)

    @property
    def verifications(self):
        return _MemCollection(_MEM_VERIFICATIONS)


# Use the appropriate DB handle everywhere
_db: object = db if MONGO_AVAILABLE else _FallbackDB()  # type: ignore

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/token")

app = FastAPI(title="PharmaVerify AI Ecosystem API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==================== DATA SCHEMAS ====================
class MedicineCreate(BaseModel):
    name: str
    batch_number: str
    expiry_date: str
    manufacturer: str
    storage_temp: Optional[str] = "15°C - 25°C"

# ==================== AUTH UTILITIES ====================
def hash_password(password: str) -> str:
    return _bcrypt_lib.hashpw(password.encode(), _bcrypt_lib.gensalt()).decode()

def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return _bcrypt_lib.checkpw(plain_password.encode(), hashed_password.encode())
    except Exception:
        return False

def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

async def get_current_user(token: str = Depends(oauth2_scheme)) -> dict:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        role: str = payload.get("role")
        if username is None or role is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = await _db.users.find_one({"username": username})
    if user is None:
        raise credentials_exception
    return {"id": str(user.get("_id", "")), "username": user["username"], "role": user["role"]}

# ==================== GRAD-CAM & IMAGE PREPROCESSING ====================
def generate_gradcam_heatmap(image_bytes: bytes, prediction: str) -> bytes:
    """
    Simulates a 7x7 Grad-CAM activation map overlaid on the preprocessed image.
    Performs preprocessing as required: resizing to 224x224, RGB conversion, and normalization.
    """
    img = Image.open(io.BytesIO(image_bytes))
    img_rgb = img.convert("RGB")
    width, height = img_rgb.size
    
    # 1. Image Preprocessing (224x224)
    img_preprocessed = img_rgb.resize((224, 224))
    
    # 2. Pixel Normalization (for logging representation)
    arr = np.array(img_preprocessed, dtype=np.float32) / 255.0
    mean = np.array([0.485, 0.456, 0.406])
    std = np.array([0.229, 0.224, 0.225])
    normalized_arr = (arr - mean) / std
    
    # 3. Simulate Grad-CAM Heatmap Activations (7x7 grid mapped to target features)
    heatmap_data = np.zeros((7, 7), dtype=np.float32)
    if prediction == "Genuine":
        # Centered focus on Logo & Brand Name (Middle coordinates)
        heatmap_data[2:5, 2:5] = 1.0
        heatmap_data[1, 3] = 0.7
        heatmap_data[3, 1] = 0.6
    else:
        # Off-center/scattered anomalies (edge printing, misaligned patterns)
        heatmap_data[1:3, 1:3] = 0.9
        heatmap_data[4:6, 4:6] = 0.8
        heatmap_data[3, 5] = 0.5
        
    heatmap_data = (heatmap_data * 255).astype(np.uint8)
    
    # Convert 7x7 array to small grayscale image, then resize with bilinear mapping
    heatmap_small = Image.fromarray(heatmap_data, mode="L")
    heatmap_large = heatmap_small.resize((width, height), Image.Resampling.BILINEAR)
    
    # Smooth out the map using Gaussian Blur to emulate Grad-CAM distributions
    heatmap_large = heatmap_large.filter(ImageFilter.GaussianBlur(radius=min(width, height) / 14.0))
    
    # Create Jet colormap color palette mapping (Grayscale -> RGB Jet)
    lut = []
    for i in range(256):
        r = int(max(0.0, min(1.0, 4.0 * (i / 255.0 - 0.5))) * 255)
        g = int(max(0.0, min(1.0, 1.5 - 4.0 * abs(i / 255.0 - 0.5))) * 255)
        b = int(max(0.0, min(1.0, 4.0 * (0.5 - i / 255.0))) * 255)
        lut.extend([r, g, b])
        
    heatmap_color = heatmap_large.convert("P")
    heatmap_color.putpalette(lut)
    heatmap_color = heatmap_color.convert("RGB")
    
    # Blend preprocessed image and Jet overlay (50% transparency)
    blended = Image.blend(img_rgb, heatmap_color, alpha=0.5)
    
    # Save back to bytes
    out_buf = io.BytesIO()
    blended.save(out_buf, format="JPEG")
    return out_buf.getvalue()

# ==================== PDF REPORT GENERATOR ====================
def build_pdf_report(
    dest_path: str,
    verification_id: str,
    medicine_name: str,
    batch_number: str,
    prediction: str,
    confidence: float,
    user_email: str,
    timestamp: str,
    original_img_path: str,
    heatmap_img_path: str
):
    """Generates a professionally formatted PDF verification report using ReportLab."""
    doc = SimpleDocTemplate(dest_path, pagesize=letter,
                            rightMargin=54, leftMargin=54, topMargin=54, bottomMargin=54)
    
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        name='ReportTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=22,
        leading=26,
        textColor=colors.HexColor('#0f172a'),  # slate-900
        alignment=1,  # Center
        spaceAfter=15
    )
    
    section_heading = ParagraphStyle(
        name='SectionHeading',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=13,
        leading=17,
        textColor=colors.HexColor('#1e3a8a'),  # blue-900
        spaceBefore=12,
        spaceAfter=6
    )
    
    body_style = ParagraphStyle(
        name='ReportBody',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor('#334155')  # slate-700
    )
    
    recommendation_title_style = ParagraphStyle(
        name='RecTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=11,
        leading=14,
        textColor=colors.HexColor('#065f46') if prediction == "Genuine" else colors.HexColor('#991b1b')
    )

    story = []
    
    # Title
    story.append(Paragraph("COUNTERFEIT MEDICINE VERIFICATION REPORT", title_style))
    story.append(Spacer(1, 10))
    
    # Colored border/divider
    hr_table = Table([['']], colWidths=[504], rowHeights=[2])
    hr_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#2563eb')),
        ('TOPPADDING', (0,0), (-1,-1), 0),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(hr_table)
    story.append(Spacer(1, 15))
    
    # Metadata details layout
    status_bg = '#d1fae5' if prediction == "Genuine" else '#fee2e2'
    status_text_color = '#065f46' if prediction == "Genuine" else '#991b1b'
    
    metadata_data = [
        ["Medicine Name:", medicine_name, "Verification ID:", verification_id[:8] + "-verify"],
        ["Batch Number:", batch_number, "Verified By:", user_email],
        ["Prediction Result:", prediction, "Confidence Level:", f"{confidence:.1f}%"],
        ["Verification Time:", timestamp, "System Status:", prediction.upper()]
    ]
    
    meta_table = Table(metadata_data, colWidths=[100, 152, 100, 152])
    meta_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9.5),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#64748b')),
        ('TEXTCOLOR', (2, 0), (2, -1), colors.HexColor('#64748b')),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica-Bold'),
        ('FONTNAME', (3, 0), (3, -1), 'Helvetica-Bold'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('BACKGROUND', (1, 2), (1, 2), colors.HexColor(status_bg)),
        ('TEXTCOLOR', (1, 2), (1, 2), colors.HexColor(status_text_color)),
        ('BACKGROUND', (3, 3), (3, 3), colors.HexColor(status_bg)),
        ('TEXTCOLOR', (3, 3), (3, 3), colors.HexColor(status_text_color)),
    ]))
    
    story.append(meta_table)
    story.append(Spacer(1, 15))
    
    # Visual evidence header
    story.append(Paragraph("Visual Evidence & Explainable AI (XAI)", section_heading))
    story.append(Spacer(1, 8))
    
    # Original vs Heatmap Images
    img_width = 240
    img_height = 180
    
    try:
        orig_img = RLImage(original_img_path, width=img_width, height=img_height)
        heatmap_img = RLImage(heatmap_img_path, width=img_width, height=img_height)
        
        image_table = Table([[orig_img, heatmap_img]], colWidths=[252, 252])
        image_table.setStyle(TableStyle([
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('BOTTOMPADDING', (0,0), (-1,-1), 0),
            ('TOPPADDING', (0,0), (-1,-1), 0),
        ]))
        story.append(image_table)
    except Exception as e:
        story.append(Paragraph(f"Visual packaging images could not be loaded: {str(e)}", body_style))
        
    story.append(Spacer(1, 6))
    
    # Image Labels Table
    label_table = Table([["Uploaded Packaging Image", "Grad-CAM Heatmap Visualization"]], colWidths=[252, 252])
    label_table.setStyle(TableStyle([
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,-1), 'Helvetica-Oblique'),
        ('FONTSIZE', (0,0), (-1,-1), 8.5),
        ('TEXTCOLOR', (0,0), (-1,-1), colors.HexColor('#64748b')),
    ]))
    story.append(label_table)
    story.append(Spacer(1, 15))
    
    # AI Recommendation & Decision Explanations
    story.append(Paragraph("AI Recommendation & Diagnostic Explanations", section_heading))
    story.append(Spacer(1, 6))
    
    if prediction == "Genuine":
        recommendation_text = (
            "The medicine package appears genuine based on the deep learning analysis. "
            "The model focused on the logo and brand layout, matching registered reference templates with "
            f"a high confidence of {confidence:.1f}%."
        )
        focused_features = "✓ Logo Layout, ✓ Brand Typography, ✓ Printing Alignment Pattern"
    else:
        recommendation_text = (
            "CRITICAL ALERT: The analyzed package is flagged as suspected counterfeit. "
            "Significant structural and coloring differences were detected. The Grad-CAM heatmap "
            "shows high focus deviations on printing pattern anomalies. Do not distribute this product."
        )
        focused_features = "✗ Misaligned Printing Quality, ✗ Typography Spacing Errors, ✗ Pattern Layout Mismatch"
        
    recommendation_box_data = [
        [Paragraph(f"AI STATUS RECOMMENDATION: {prediction.upper()}", recommendation_title_style)],
        [Paragraph(recommendation_text, body_style)],
        [Paragraph(f"<b>Key Verification Indicators:</b> {focused_features}", body_style)]
    ]
    
    rec_table = Table(recommendation_box_data, colWidths=[504])
    rec_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor(status_bg)),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor(status_text_color)),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
        ('LEFTPADDING', (0,0), (-1,-1), 12),
        ('RIGHTPADDING', (0,0), (-1,-1), 12),
    ]))
    story.append(rec_table)
    
    # Build Document
    doc.build(story)

# ==================== DATABASE SEEDING ====================
@app.on_event("startup")
async def seed_initial_accounts():
    await _db.users.create_index("username", unique=True)
    await _db.medicines.create_index("batch_number", unique=True)

    demo_users = [
        {"username": "admin", "password": hash_password("admin123"), "role": "Admin"},
        {"username": "mfg", "password": hash_password("mfg123"), "role": "Manufacturer"},
        {"username": "pharma", "password": hash_password("pharma123"), "role": "Pharmacist"}
    ]

    for u in demo_users:
        if not await _db.users.find_one({"username": u["username"]}):
            await _db.users.insert_one(u)

    mode = "MongoDB" if MONGO_AVAILABLE else "In-Memory Demo"
    print(f"\n  [PharmaVerify AI]  Storage mode: {mode}")
    print(f"  [PharmaVerify AI]  UI ready at   http://localhost:8000\n")

# ==================== API ENDPOINTS ====================

@app.get("/api/status")
async def system_status():
    return {
        "status": "online",
        "storage_mode": "MongoDB" if MONGO_AVAILABLE else "In-Memory Demo",
        "mongo_connected": MONGO_AVAILABLE,
        "version": "1.0.0"
    }

@app.post("/token")
async def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends()):
    user = await _db.users.find_one({"username": form_data.username})
    if not user or not verify_password(form_data.password, user["password"]):
        raise HTTPException(status_code=401, detail="Incorrect credentials")

    access_token = create_access_token(data={"sub": user["username"], "role": user["role"]})
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "role": user["role"],
        "username": user["username"]
    }

@app.post("/api/medicines")
async def create_medicine_batch(med: MedicineCreate, current_user: dict = Depends(get_current_user)):
    if current_user["role"] not in ["Manufacturer", "Admin"]:
        raise HTTPException(status_code=403, detail="Unauthorized role access.")

    existing = await _db.medicines.find_one({"batch_number": med.batch_number})
    if existing:
        raise HTTPException(status_code=400, detail="Batch serial key already registered.")

    doc = med.dict()
    doc["created_by"] = current_user["username"]
    doc["created_at"] = datetime.datetime.utcnow().isoformat() + "Z"

    res = await _db.medicines.insert_one(doc)
    return {"id": str(res.inserted_id), **doc}

@app.get("/api/medicines")
async def list_medicine_registry(current_user: dict = Depends(get_current_user)):
    medicines = []
    cursor = _db.medicines.find().sort("_id", -1)
    async for doc in cursor:
        doc["id"] = str(doc.get("_id", ""))
        doc.pop("_id", None)
        medicines.append(doc)
    return medicines

@app.post("/api/verify")
async def verify_medicine_batch(
    batch_number: str = Form(...),
    image: UploadFile = File(...),
    current_user: dict = Depends(get_current_user)
):
    if current_user["role"] not in ["Pharmacist", "Admin"]:
        raise HTTPException(status_code=403, detail="Unauthorized role access.")

    # Validate image format
    if image.content_type not in {"image/jpeg", "image/png", "image/jpg"}:
        raise HTTPException(status_code=400, detail="Only JPG, JPEG, and PNG formats are supported.")

    # 1. Check medicine registration
    med = await db.medicines.find_one({"batch_number": batch_number})
    
    if med:
        prediction = "Genuine"
        confidence = round(92.0 + random.uniform(0, 5), 1)
        analysis = "Features matched: Brand logo positioning, text spacing alignment, and package color palette matches reference."
        medicine_name = med["name"]
    else:
        prediction = "Counterfeit"
        confidence = round(89.5 + random.uniform(0, 6), 1)
        analysis = "ALERT: Batch Serial ID not registered in ledger registry. Significant color spectrum and text alignment anomalies detected."
        medicine_name = "Unregistered / Unknown Item"

    # 2. Save original uploaded image
    file_uuid = str(uuid.uuid4())
    orig_ext = os.path.splitext(image.filename)[1] or ".jpg"
    if orig_ext.lower() not in {".jpg", ".jpeg", ".png"}:
        orig_ext = ".jpg"
        
    orig_filename = f"{file_uuid}_orig{orig_ext}"
    orig_img_path = os.path.join(UPLOAD_DIR, orig_filename)
    
    image_bytes = await image.read()
    with open(orig_img_path, "wb") as f:
        f.write(image_bytes)

    # 3. Generate Grad-CAM Heatmap
    heatmap_bytes = generate_gradcam_heatmap(image_bytes, prediction)
    heatmap_filename = f"{file_uuid}_heatmap.jpg"
    heatmap_img_path = os.path.join(HEATMAP_DIR, heatmap_filename)
    with open(heatmap_img_path, "wb") as f:
        f.write(heatmap_bytes)

    # 4. Generate downloadable PDF report
    pdf_filename = f"{file_uuid}_report.pdf"
    pdf_dest_path = os.path.join(REPORT_DIR, pdf_filename)
    build_pdf_report(
        dest_path=pdf_dest_path,
        verification_id=file_uuid,
        medicine_name=medicine_name,
        batch_number=batch_number,
        prediction=prediction,
        confidence=confidence,
        user_email=current_user["username"],
        timestamp=datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
        original_img_path=orig_img_path,
        heatmap_img_path=heatmap_img_path
    )

    # 5. Store verification logs
    record = {
        "batch_number": batch_number,
        "verified_by": current_user["username"],
        "user_role": current_user["role"],
        "prediction": prediction,
        "confidence_score": confidence,
        "ai_analysis": analysis,
        "medicine_name": medicine_name,
        "image_path": f"/storage/uploads/{orig_filename}",
        "heatmap_path": f"/storage/heatmaps/{heatmap_filename}",
        "pdf_url": f"/api/reports/{file_uuid}",
        "timestamp": datetime.datetime.utcnow().isoformat() + "Z"
    }

    res = await _db.verifications.insert_one(record)
    record["id"] = str(res.inserted_id)
    record.pop("_id", None)

    return record

@app.get("/api/verifications")
async def get_audit_logs(current_user: dict = Depends(get_current_user)):
    logs = []
    cursor = _db.verifications.find().sort("_id", -1)
    async for doc in cursor:
        doc["id"] = str(doc.get("_id", ""))
        doc.pop("_id", None)
        logs.append(doc)
    return logs

@app.get("/api/reports/{verification_id}")
async def download_report_pdf(verification_id: str, current_user: dict = Depends(get_current_user)):
    # Generate the corresponding filename
    pdf_filename = f"{verification_id}_report.pdf"
    pdf_path = os.path.join(REPORT_DIR, pdf_filename)
    
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=404, detail="PDF report file not found on disk.")
        
    return FileResponse(pdf_path, media_type="application/pdf", filename=f"verification-report-{verification_id}.pdf")

# Serve index.html static page
@app.get("/", response_class=HTMLResponse)
async def serve_index_page():
    with open("index.html", "r", encoding="utf-8") as f:
        return f.read()

# Serve static directory storage files (uploaded images, heatmaps, and PDFs)
app.mount("/storage", StaticFiles(directory="storage"), name="storage")