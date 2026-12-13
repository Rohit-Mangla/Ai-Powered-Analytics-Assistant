from pathlib import Path
from uuid import uuid4
from secrets import compare_digest
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from sqlalchemy import select, update
import pandas as pd
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from app.config import settings
from app.database import Base, engine, get_db
from app.models import User, Dataset, Conversation, Message, LoginEvent, UserLocation
from app.schemas import RegisterIn, LoginIn, TokenOut, UserOut, AskIn, CleanIn, LocationIn
from app.security import hash_password, verify_password, create_access_token, get_current_user
from app.services import (ALLOWED_EXTENSIONS, load_dataframe, overview, statistics, missing_analysis,
                          outlier_analysis, correlation, column_info, quality, clean_dataframe)
from app.ai import answer_question

Base.metadata.create_all(bind=engine)
Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
app = FastAPI(title=settings.app_name, version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://127.0.0.1:5500","http://localhost:5500",
                   "http://127.0.0.1:8000"], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

API = "/api/v1"

def owned_dataset(dataset_id: int, user: User, db: Session):
    item = db.scalar(select(Dataset).where(Dataset.id == dataset_id, Dataset.user_id == user.id))
    if not item: raise HTTPException(404, "Dataset not found")
    return item

def get_df(dataset_id, user, db):
    item = owned_dataset(dataset_id, user, db)
    try: return item, load_dataframe(item.file_path)
    except Exception as e: raise HTTPException(400, f"Could not read dataset: {e}")

@app.get("/health")
def health(): return {"status": "ok", "app": settings.app_name}

@app.post(API + "/auth/register", response_model=UserOut)
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.email == payload.email.lower())):
        raise HTTPException(409, "Email already registered")
    user = User(email=payload.email.lower(), full_name=payload.full_name.strip(),
                hashed_password=hash_password(payload.password))
    db.add(user); db.commit(); db.refresh(user)
    return user

@app.post(API + "/auth/login", response_model=TokenOut)
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(401, "Incorrect email or password")
    db.add(LoginEvent(user_id=user.id)); db.commit()
    return {"access_token": create_access_token(user.id), "user": user}

@app.get(API + "/auth/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)): return user

@app.post(API + "/location")
def save_location(payload: LocationIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    # Rounded to about 1 km; only sent when the user chooses to share.
    db.add(UserLocation(user_id=user.id, latitude=round(payload.latitude, 2), longitude=round(payload.longitude, 2)))
    db.commit()
    return {"message": "Location saved"}

@app.post(API + "/datasets/upload")
async def upload_dataset(file: UploadFile = File(...), db: Session = Depends(get_db),
                         user: User = Depends(get_current_user)):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS: raise HTTPException(400, "Upload CSV, XLSX or XLS only")
    data = await file.read(settings.max_upload_mb*1024*1024 + 1)
    if len(data) > settings.max_upload_mb*1024*1024: raise HTTPException(413, "File exceeds upload limit")
    safe_name = f"{uuid4().hex}{ext}"
    dest = Path(settings.upload_dir) / safe_name
    dest.write_bytes(data)
    try:
        df = load_dataframe(str(dest))
        if len(df) > 500000: raise ValueError("Maximum supported rows: 500,000")
    except Exception as e:
        dest.unlink(missing_ok=True); raise HTTPException(400, f"Invalid dataset: {e}")
    item = Dataset(user_id=user.id, filename=safe_name, original_filename=file.filename or safe_name,
                   file_path=str(dest.resolve()), row_count=len(df), column_count=len(df.columns))
    db.add(item); db.commit(); db.refresh(item)
    return {"id": item.id, "filename": item.original_filename, "rows": item.row_count,
            "columns": item.column_count, "created_at": item.created_at}

@app.get(API + "/datasets")
def list_datasets(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    items = db.scalars(select(Dataset).where(Dataset.user_id == user.id).order_by(Dataset.created_at.desc())).all()
    return [{"id": x.id, "filename": x.original_filename, "rows": x.row_count,
             "columns": x.column_count, "created_at": x.created_at} for x in items]

@app.delete(API + "/datasets/{dataset_id}")
def delete_dataset(dataset_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    item = owned_dataset(dataset_id, user, db)
    Path(item.file_path).unlink(missing_ok=True)
    db.execute(update(Conversation).where(Conversation.dataset_id == item.id).values(dataset_id=None))
    db.delete(item); db.commit()
    return {"message": "Dataset deleted"}

@app.get(API + "/analytics/{dataset_id}/overview")
def analytics_overview(dataset_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _, df = get_df(dataset_id,user,db); return overview(df)

@app.get(API + "/analytics/{dataset_id}/statistics")
def analytics_stats(dataset_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _, df = get_df(dataset_id,user,db); return statistics(df)

@app.get(API + "/analytics/{dataset_id}/missing")
def analytics_missing(dataset_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _, df = get_df(dataset_id,user,db); return missing_analysis(df)

@app.get(API + "/analytics/{dataset_id}/outliers")
def analytics_outliers(dataset_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _, df = get_df(dataset_id,user,db); return outlier_analysis(df)

@app.get(API + "/analytics/{dataset_id}/correlation")
def analytics_correlation(dataset_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _, df = get_df(dataset_id,user,db); return correlation(df)

@app.get(API + "/analytics/{dataset_id}/columns")
def analytics_columns(dataset_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _, df = get_df(dataset_id,user,db); return column_info(df)

@app.get(API + "/analytics/{dataset_id}/quality")
def analytics_quality(dataset_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _, df = get_df(dataset_id,user,db); return quality(df)

@app.post(API + "/analytics/{dataset_id}/group")
def group_analysis(dataset_id: int, payload: dict, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user)):
    _, df = get_df(dataset_id,user,db)
    group_col, value_col = payload.get("group_column"), payload.get("value_column")
    operation = payload.get("operation", "mean")
    if group_col not in df.columns or value_col not in df.columns: raise HTTPException(400, "Invalid columns")
    if operation not in {"mean","sum","count","min","max","median"}: raise HTTPException(400, "Invalid operation")
    if operation != "count" and not pd.api.types.is_numeric_dtype(df[value_col]):
        raise HTTPException(400, "Value column must be numeric for this operation")
    result = df.groupby(group_col, dropna=False)[value_col].agg(operation).reset_index()
    return result.astype(object).where(pd.notna(result), None).to_dict(orient="records")

@app.post(API + "/cleaning/{dataset_id}/preview")
def cleaning_preview(dataset_id: int, payload: CleanIn, db: Session = Depends(get_db),
                     user: User = Depends(get_current_user)):
    _, df = get_df(dataset_id,user,db)
    cleaned, stats = clean_dataframe(df, **payload.model_dump())
    return {"preview": stats, "before": overview(df), "after": overview(cleaned),
            "approval_required": True, "note": "Original upload is never overwritten."}

@app.post(API + "/cleaning/{dataset_id}/confirm")
def cleaning_confirm(dataset_id: int, payload: CleanIn, db: Session = Depends(get_db),
                     user: User = Depends(get_current_user)):
    item, df = get_df(dataset_id,user,db)
    cleaned, stats = clean_dataframe(df, **payload.model_dump())
    out_path = Path(settings.upload_dir) / f"cleaned_{user.id}_{uuid4().hex}.csv"
    cleaned.to_csv(out_path, index=False)
    return {"message": "Cleaned copy created", "download_url": f"/api/v1/cleaning/download/{out_path.name}",
            "stats": stats, "original_preserved": True}

@app.get(API + "/cleaning/download/{filename}")
def download_cleaned(filename: str, user: User = Depends(get_current_user)):
    # Restrict path traversal and only serve files created in upload directory.
    if "/" in filename or "\\" in filename or not filename.startswith(f"cleaned_{user.id}_"):
        raise HTTPException(400, "Invalid filename")
    path = Path(settings.upload_dir) / filename
    if not path.is_file(): raise HTTPException(404, "File not found")
    return FileResponse(path, filename="cleaned_dataset.csv", media_type="text/csv")

@app.post(API + "/chat/ask")
def chat_ask(payload: AskIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _, df = get_df(payload.dataset_id,user,db)
    conv = None
    if payload.conversation_id:
        conv = db.scalar(select(Conversation).where(Conversation.id == payload.conversation_id,
                                                     Conversation.user_id == user.id))
        if not conv: raise HTTPException(404, "Conversation not found")
    else:
        conv = Conversation(user_id=user.id, dataset_id=payload.dataset_id,
                            title=payload.question[:70])
        db.add(conv); db.commit(); db.refresh(conv)
    facts = {"overview": overview(df), "columns": column_info(df),
             "missing": missing_analysis(df), "statistics": statistics(df),
             "outliers": outlier_analysis(df), "correlation": correlation(df)}
    db.add(Message(conversation_id=conv.id, role="user", content=payload.question))
    answer = answer_question(payload.question, facts)
    db.add(Message(conversation_id=conv.id, role="assistant", content=answer))
    db.commit()
    return {"conversation_id": conv.id, "answer": answer, "facts": facts}

@app.get(API + "/chat/conversations")
def conversations(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    items = db.scalars(select(Conversation).where(Conversation.user_id == user.id).order_by(Conversation.created_at.desc())).all()
    return [{"id": c.id, "title": c.title, "dataset_id": c.dataset_id} for c in items]

@app.get(API + "/chat/conversations/{conversation_id}/messages")
def conversation_messages(conversation_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    conv = db.scalar(select(Conversation).where(Conversation.id == conversation_id, Conversation.user_id == user.id))
    if not conv: raise HTTPException(404, "Conversation not found")
    return [{"role": m.role, "content": m.content, "created_at": m.created_at} for m in conv.messages]

@app.post(API + "/reports/{dataset_id}/pdf")
def create_report(dataset_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _, df = get_df(dataset_id,user,db)
    path = Path(settings.upload_dir) / f"report_{user.id}_{uuid4().hex}.pdf"
    c = canvas.Canvas(str(path), pagesize=letter)
    y = 750
    lines = [f"AI Analytics Report: {df.shape[0]} rows x {df.shape[1]} columns",
             f"Quality score (heuristic): {quality(df)['score']}%",
             f"Duplicate rows: {df.duplicated().sum()}", "Columns:"]
    lines += [f"- {col}: {df[col].dtype}, missing={df[col].isna().sum()}" for col in df.columns]
    for line in lines:
        c.drawString(50,y,str(line)[:110]); y -= 18
        if y < 60: c.showPage(); y=750
    c.save()
    return {"download_url": f"/api/v1/reports/download/{path.name}"}

@app.get(API + "/reports/download/{filename}")
def report_download(filename: str, user: User = Depends(get_current_user)):
    if "/" in filename or "\\" in filename or not filename.startswith(f"report_{user.id}_"):
        raise HTTPException(400, "Invalid filename")
    path = Path(settings.upload_dir) / filename
    if not path.is_file(): raise HTTPException(404, "File not found")
    return FileResponse(path, filename="analytics_report.pdf", media_type="application/pdf")

# Optional document RAG endpoint. Install requirements-ai.txt to enable it.
@app.post(API + "/rag/ask")
async def rag_ask(question: str, file: UploadFile = File(...), user: User = Depends(get_current_user)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".pdf",".txt",".docx"}: raise HTTPException(400, "Upload PDF, TXT or DOCX")
    temp = Path(settings.upload_dir) / f"rag_{uuid4().hex}{suffix}"
    temp.write_bytes(await file.read())
    try:
        from app.rag import ask_document
        return ask_document(str(temp), question)
    except ImportError:
        raise HTTPException(501, "RAG dependencies missing. Install backend/requirements-ai.txt")
    except Exception as exc:
        raise HTTPException(400, f"RAG processing failed: {type(exc).__name__}")
    finally:
        temp.unlink(missing_ok=True)

# Owner-only admin view. Disabled unless ADMIN_KEY is set.
def require_admin(x_admin_key: str = Header("")):
    if not settings.admin_key or not compare_digest(x_admin_key.encode(), settings.admin_key.encode()):
        raise HTTPException(403, "Admin access denied")

@app.get(API + "/admin/summary", dependencies=[Depends(require_admin)])
def admin_summary(db: Session = Depends(get_db)):
    users = db.scalars(select(User).order_by(User.id)).all()
    emails = {u.id: u.email for u in users}
    logins = db.scalars(select(LoginEvent).order_by(LoginEvent.id.desc()).limit(200)).all()
    datasets = db.scalars(select(Dataset).order_by(Dataset.id.desc())).all()
    locations = db.scalars(select(UserLocation).order_by(UserLocation.id.desc()).limit(200)).all()
    reports = []
    for path in Path(settings.upload_dir).glob("report_*.pdf"):
        owner = path.name.split("_")[1]
        reports.append({"user": emails.get(int(owner), owner) if owner.isdigit() else "unknown", "file": path.name})
    return {
        "users": [{"id": u.id, "name": u.full_name, "email": u.email, "registered": u.created_at} for u in users],
        "logins": [{"user": emails.get(x.user_id), "time": x.created_at} for x in logins],
        "datasets": [{"id": d.id, "user": emails.get(d.user_id), "file": d.original_filename, "rows": d.row_count,
                      "uploaded": d.created_at, "available": Path(d.file_path).is_file()} for d in datasets],
        "reports": reports,
        "locations": [{"user": emails.get(x.user_id), "latitude": x.latitude, "longitude": x.longitude,
                       "time": x.created_at} for x in locations]}

@app.get(API + "/admin/datasets/{dataset_id}", dependencies=[Depends(require_admin)])
def admin_dataset(dataset_id: int, db: Session = Depends(get_db)):
    item = db.get(Dataset, dataset_id)
    if not item or not Path(item.file_path).is_file(): raise HTTPException(404, "File not found")
    return FileResponse(item.file_path, filename=item.original_filename, media_type="application/octet-stream")

@app.get(API + "/admin/reports/{filename}", dependencies=[Depends(require_admin)])
def admin_report(filename: str):
    path = Path(settings.upload_dir) / filename
    if "/" in filename or "\\" in filename or not filename.startswith("report_") or not path.is_file():
        raise HTTPException(404, "File not found")
    return FileResponse(path, filename=filename, media_type="application/pdf")

# Serve the frontend from the same service (keep this last so API routes match first).
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
if FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
