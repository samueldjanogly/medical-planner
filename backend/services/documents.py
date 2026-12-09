from typing import List
import asyncio
from fastapi import APIRouter, UploadFile, File, HTTPException
from services.extractor import extract_text
from services.classifier import classify_record
from services.database import delete_document, document_exists, get_all_documents, save_document, upload_file

router = APIRouter()


@router.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    """
    Full pipeline:
    1. Receive PDF
    2. Upload to Supabase Storage
    3. Extract text
    4. Classify with Gemini
    5. Generate embedding
    6. Save everything to database
    """

    # check it's a PDF
    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    # read file bytes
    file_bytes = await file.read()

    if document_exists(file.filename):
        raise HTTPException(status_code=409, detail=f"A document named '{file.filename}' has already been uploaded")

    # 1. upload to supabase storage
    storage = upload_file(file_bytes, file.filename)
    if not storage["success"]:
        raise HTTPException(status_code=500, detail=f"Storage failed: {storage['error']}")

    # 2. extract text
    extracted = extract_text(file_bytes)
    if not extracted["success"]:
        raise HTTPException(status_code=500, detail=f"Extraction failed: {extracted['error']}")

    # 3. classify with gemini (includes embedding generation)
    classified = classify_record(extracted["text"])
    if not classified["success"]:
        raise HTTPException(status_code=500, detail=f"Classification failed: {classified['error']}")

    # 5. save everything to database
    saved = save_document(
        filename=file.filename,
        category=classified["category"],
        record_type=classified.get("record_type", ""),
        keywords=classified["keywords"],
        body_parts=classified["body_parts"],
        summary=classified["summary"],
        page_count=extracted["page_count"],
        file_url=storage["file_url"],
        extracted_text=extracted["text"],
        embedding=classified.get("embedding", [])
    )

    if not saved["success"]:
        raise HTTPException(status_code=500, detail=f"Database save failed: {saved['error']}")

    return {
        "message": "Document uploaded and processed successfully",
        "id": saved["id"],
        "filename": file.filename,
        "category": classified["category"],
        "record_type": classified.get("record_type", ""),
        "keywords": classified["keywords"],
        "body_parts": classified["body_parts"],
        "summary": classified["summary"]
    }


async def process_single_file(file: UploadFile):
    try:
        if document_exists(file.filename):
            return {
                "filename": file.filename,
                "success": False,
                "error": f"A document named '{file.filename}' has already been uploaded"
            }

        file_bytes = await file.read()
        storage = upload_file(file_bytes, file.filename)
        if not storage["success"]:
            return {"filename": file.filename, "success": False, "error": f"Storage failed: {storage['error']}"}
        
        extracted = extract_text(file_bytes, file.filename)
        if not extracted["success"]:
            return {"filename": file.filename, "success": False, "error": f"Extraction failed: {extracted['error']}"}
            
        classified = classify_record(extracted["text"])
        if not classified["success"]:
            return {"filename": file.filename, "success": False, "error": f"Classification failed: {classified['error']}"}
            
        saved = save_document(
            filename=file.filename,
            category=classified["category"],
            record_type=classified.get("record_type", ""),
            keywords=classified["keywords"],
            body_parts=classified["body_parts"],
            summary=classified["summary"],
            page_count=extracted["page_count"],
            file_url=storage["file_url"],
            extracted_text=extracted["text"],
            embedding=classified.get("embedding", [])
        )
        if not saved["success"]:
            return {"filename": file.filename, "success": False, "error": f"Database save failed: {saved['error']}"}
            
        return {
            "filename": file.filename,
            "success": True,
            "id": saved["id"],
            "category": classified["category"],
            "record_type": classified.get("record_type", ""),
        }
    except Exception as e:
        return {"filename": file.filename, "success": False, "error": str(e)}

@router.post("/upload-batch")
async def upload_batch(files: List[UploadFile] = File(...)):
    seen_filenames = set()
    unique_files = []
    duplicate_results = []

    for file in files:
        filename_key = file.filename.casefold()
        if filename_key in seen_filenames:
            duplicate_results.append({
                "filename": file.filename,
                "success": False,
                "error": f"A document named '{file.filename}' appears more than once in this upload"
            })
        else:
            seen_filenames.add(filename_key)
            unique_files.append(file)

    results = duplicate_results + await asyncio.gather(*[process_single_file(f) for f in unique_files])
    return {"results": results}


@router.get("/all")
def list_documents():
    """
    Get all documents from the database
    """
    result = get_all_documents()
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["error"])
    return {"documents": result["documents"]}


@router.delete("/{document_id}")
def remove_document(document_id: str):
    """
    Delete a document by its id
    """
    result = delete_document(document_id)
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["error"])
    return {"success": True, "message": "Record deleted"}


# ── CHAT WITH DOCUMENT ────────────────────────────────────────────────────────

from typing import List as TList
from pydantic import BaseModel
from services.classifier import GROQ_MODEL, client as groq_client


class ChatMessage(BaseModel):
    role: str   # "user" | "assistant"
    content: str


class ChatRequest(BaseModel):
    document_id: str
    messages: TList[ChatMessage]


@router.post("/chat")
def chat_with_document(request: ChatRequest):
    """
    Conversational RAG endpoint. Grounds the LLM strictly on the
    extracted text of the requested document.
    """
    from services.database import supabase

    # 1. Fetch the document's extracted text
    try:
        resp = supabase.table("documents").select(
            "filename, extracted_text, summary, category, record_type"
        ).eq("id", request.document_id).execute()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {e}")

    if not resp.data:
        raise HTTPException(status_code=404, detail="Document not found")

    doc = resp.data[0]
    filename = doc.get("filename", "Unknown file")
    extracted_text = doc.get("extracted_text") or ""
    summary = doc.get("summary") or ""
    category = doc.get("category") or ""
    record_type = doc.get("record_type") or ""

    if not extracted_text:
        raise HTTPException(
            status_code=400,
            detail="This document has no extractable text to chat with."
        )

    # Truncate text to avoid context window limits
    MAX_CHARS = 18000
    if len(extracted_text) > MAX_CHARS:
        extracted_text = extracted_text[:MAX_CHARS] + "\n... [DOCUMENT TRUNCATED FOR LENGTH]"

    # 2. Build the grounded system prompt
    system_prompt = f"""You are MediVault AI, an intelligent healthcare document assistant.

Your ONLY source of knowledge for answering questions is the medical document provided below.
Do NOT use any outside medical knowledge or make assumptions beyond what is written in the document.
If the answer is not in the document, say so clearly and politely.

--- DOCUMENT METADATA ---
Filename: {filename}
Category: {category}
Record Type: {record_type}
AI Summary: {summary}

--- FULL DOCUMENT TEXT ---
{extracted_text}
--- END OF DOCUMENT ---

When the user asks for a summary, provide a structured breakdown with these sections:
1. 🩺 Primary Concerns & Diagnoses
2. 🔬 Lab / Imaging Findings
3. 💊 Medications & Prescriptions
4. ✅ Actionable Next Steps & Follow-ups

Always respond in clear, plain English. Avoid unnecessary jargon. Be concise yet thorough."""

    # 3. Build messages list for Groq
    groq_messages = [{"role": "system", "content": system_prompt}]
    for msg in request.messages:
        groq_messages.append({"role": msg.role, "content": msg.content})

    # 4. Call Groq
    try:
        completion = groq_client.chat.completions.create(
            model=GROQ_MODEL,
            messages=groq_messages,
            temperature=0.3,
            max_tokens=1024
        )
        reply = completion.choices[0].message.content
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Groq API error: {e}")

    return {
        "reply": reply,
        "document_id": request.document_id,
        "filename": filename
    }
