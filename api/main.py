import os
import uuid
import csv
from fastapi import FastAPI, HTTPException, UploadFile, File
from pydantic import BaseModel
from typing import List, Optional
import PyPDF2
from agent import app as agent_app
from langchain_core.messages import HumanMessage

app = FastAPI()

DATA_DIR = os.getenv("DATA_DIR", "./data")
if not os.path.exists(DATA_DIR):
    os.makedirs(DATA_DIR)

# --- Modeller ---
class ApproveRequest(BaseModel):
    thread_id: str
    updated_soap: str

class ProcessStorageRequest(BaseModel):
    filenames: List[str]

# --- Yardımcı Fonksiyonlar (Dosya Okuma) ---
def _extract_text_from_pdf(file_path):
    text = ""
    with open(file_path, "rb") as f:
        reader = PyPDF2.PdfReader(f)
        for page in reader.pages:
            text += page.extract_text() or ""
    return text

def _extract_text_from_file(file_path):
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".pdf":
        return _extract_text_from_pdf(file_path)
    elif ext == ".txt":
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
    elif ext == ".csv":
        content = []
        with open(file_path, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            for row in reader:
                content.append(" ".join(row))
        return "\n".join(content)
    return ""

# --- Endpoints ---

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/files")
def list_files():
    files = [f for f in os.listdir(DATA_DIR) if os.path.isfile(os.path.join(DATA_DIR, f))]
    return {"files": files}

@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    file_path = os.path.join(DATA_DIR, file.filename)
    with open(file_path, "wb") as f:
        f.write(await file.read())
    return {"status": "uploaded", "filename": file.filename}

@app.post("/process-storage")
async def process_storage(request: ProcessStorageRequest):
    combined_text = ""
    for filename in request.filenames:
        path = os.path.join(DATA_DIR, filename)
        if os.path.exists(path):
            combined_text += f"\n=== {filename} ===\n"
            combined_text += _extract_text_from_file(path)
    
    if not combined_text:
        raise HTTPException(status_code=400, detail="Metin cikarilamadi.")

    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    
    # Grafi baslat (soap_drafter asamasinda duracak)
    agent_app.invoke({"raw_text": combined_text}, config=config)
    
    # Mevcut durumu al (Onay bekleyen taslak)
    state = agent_app.get_state(config)
    
    return {
        "thread_id": thread_id,
        "status": "awaiting_approval",
        "soap_draft": state.values.get("soap_draft"),
        "extractions": state.values.get("extractions")
    }

@app.post("/approve")
async def approve_task(request: ApproveRequest):
    config = {"configurable": {"thread_id": request.thread_id}}
    
    # 1. Kullanicinin editlerini grafa enjekte et
    agent_app.update_state(config, {"final_note": request.updated_soap}, as_node="soap_drafter")
    
    # 2. Grafa devam et (None gonderilir cunku durum hafizada)
    agent_app.invoke(None, config=config)
    
    # 3. Final durumu al
    final_state = agent_app.get_state(config)
    
    return {
        "status": "completed",
        "final_soap_note": final_state.values.get("final_note")
    }