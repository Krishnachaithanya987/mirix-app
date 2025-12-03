import os
import shutil
import pypdf
import docx
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.memory_system.resource_memory import ResourceMemory 
from app.services.embedding_service import embedding_service
from app.services.vector_db_service import vector_db_service
from app.models.db_models import MemoryChunk 
import uuid
from fastapi.responses import FileResponse
import pytesseract
from pdf2image import convert_from_path
from PIL import Image

router = APIRouter()
FILE_STORAGE_DIR = "mirix_file_storage"
os.makedirs(FILE_STORAGE_DIR, exist_ok=True)

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp"}
TEXT_EXTENSIONS = {
    ".pdf", ".docx", ".txt", ".md", ".py", ".js", ".css", ".html",
    ".cpp", ".c", ".h", ".java", ".json"
}

@router.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    try:
        client_filename = file.filename
        file_extension = os.path.splitext(client_filename)[1].lower()
        file_id = str(uuid.uuid4())
        new_filename = f"{file_id}{file_extension}"
        permanent_file_path = os.path.join(FILE_STORAGE_DIR, new_filename)
        
        file_content_text = ""
        text_embedding = None
        image_embedding = None

        with open(permanent_file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # --- 1. HANDLE IMAGES (Fix for your Savannah Image) ---
        if file_extension in IMAGE_EXTENSIONS:
            print(f"Processing image: {client_filename}")
            
            # A. Visual Embedding (Allows searching by description like 'savannah')
            image_embedding = embedding_service.create_image_embedding(permanent_file_path)

            # B. Text Extraction (OCR)
            try:
                img = Image.open(permanent_file_path)
                file_content_text = pytesseract.image_to_string(img)
                if not file_content_text.strip():
                    file_content_text = f"[Image File: {client_filename}]"
            except Exception as e:
                file_content_text = f"[Error reading image text: {e}]"
            
            # Create text embedding of the OCR result
            text_embedding = embedding_service.create_text_embedding(file_content_text)
        
        # --- 2. HANDLE DOCUMENTS & SCANNED PDFs ---
        elif file_extension in TEXT_EXTENSIONS:
            print(f"Processing text file: {client_filename}")
            
            if file_extension == ".pdf":
                # Try standard text extraction first
                try:
                    reader = pypdf.PdfReader(permanent_file_path)
                    for page in reader.pages:
                        file_content_text += page.extract_text() or ""
                    file_content_text = file_content_text.strip()
                except Exception:
                    file_content_text = ""
                
                # FIX: If text is empty (Scanned PDF), force OCR
                if len(file_content_text) < 50:
                    print("PDF appears scanned. Running OCR...")
                    try:
                        images = convert_from_path(permanent_file_path)
                        ocr_text = ""
                        for img in images:
                            ocr_text += pytesseract.image_to_string(img) + "\n"
                        
                        if len(ocr_text.strip()) > len(file_content_text):
                            file_content_text = ocr_text
                    except Exception as e:
                        print(f"PDF OCR failed: {e}")
                        if not file_content_text:
                            file_content_text = "[Error reading scanned PDF]"

            elif file_extension == ".docx":
                try:
                    doc = docx.Document(permanent_file_path)
                    for para in doc.paragraphs:
                        file_content_text += para.text + "\n"
                except Exception:
                    file_content_text = "Error reading DOCX"
            else:
                # Other text files
                try:
                    with open(permanent_file_path, "r", encoding="utf-8") as f:
                        file_content_text = f.read()
                except:
                    file_content_text = "Error reading text file"

            text_embedding = embedding_service.create_text_embedding(file_content_text)

        # --- 3. SAVE TO DATABASE ---
        new_chunk = MemoryChunk(
            memory_type="resource",
            content=file_content_text
        )
        db.add(new_chunk)
        db.commit()
        db.refresh(new_chunk)
        
        # Save Text Vector
        if text_embedding:
            vector_db_service.add_text_embedding(text_embedding, new_chunk.id)
        
        # Save Image Vector (Visual Search)
        if image_embedding:
            vector_db_service.add_image_embedding(image_embedding, new_chunk.id)
        
        # Save Metadata
        ResourceMemory(db).add_file_metadata(
            file_id=file_id,
            filename=client_filename,
            path=permanent_file_path,
            chunk_id=new_chunk.id
        )

        vector_db_service.save_indices()

        return {"file_id": file_id, "filename": client_filename}

    except Exception as e:
        print(f"Upload error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        await file.close()

@router.get("/get/{file_id}/{filename}")
async def get_stored_file(file_id: str, filename: str, db: Session = Depends(get_db)):
    memory = ResourceMemory(db)
    metadata = memory.get_file_metadata(file_id)
    if not metadata or not os.path.exists(metadata.get('path')):
        raise HTTPException(status_code=404, detail="File not found.")
    return FileResponse(path=metadata.get('path'), filename=metadata.get('original_filename'), content_disposition_type="inline")