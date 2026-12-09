import os
import uuid
import datetime
from supabase import create_client, Client
from dotenv import load_dotenv

# Load .env from backend directory
env_path = os.path.join(os.path.dirname(__file__), "..", ".env")
load_dotenv(dotenv_path=env_path)

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

# create supabase client once
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

BUCKET_NAME = "medical-documents"


# ── FILE STORAGE ─────────────────────────────────────────────────────────────

def upload_file(file_bytes: bytes, filename: str) -> dict:
    """
    Upload a PDF to Supabase Storage.

    Args:
        file_bytes: raw PDF bytes
        filename: original filename e.g. "knee_report.pdf"

    Returns:
        dict with file_url and success
    """
    try:
        # Generate unique filename to prevent 409 conflicts
        file_ext = os.path.splitext(filename)[1]
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_name = f"{timestamp}_{uuid.uuid4().hex[:8]}{file_ext}"
        storage_path = f"uploads/{unique_name}"

        supabase.storage.from_(BUCKET_NAME).upload(
            path=storage_path,
            file=file_bytes,
            file_options={"content-type": "application/pdf"}
        )

        file_url = supabase.storage.from_(BUCKET_NAME).get_public_url(storage_path)

        return {
            "file_url": file_url,
            "storage_path": storage_path,
            "success": True,
            "error": None
        }

    except Exception as e:
        return {
            "file_url": None,
            "storage_path": None,
            "success": False,
            "error": str(e)
        }


# ── DOCUMENT DATABASE ─────────────────────────────────────────────────────────

def save_document(
    filename: str,
    category: str,
    record_type: str,
    keywords: list,
    body_parts: list,
    summary: str,
    page_count: int,
    file_url: str,
    extracted_text: str,
    embedding: list
) -> dict:
    """
    Save a processed document and its embedding to the documents table.

    Returns:
        dict with the inserted document id and success
    """
    try:
        response = supabase.table("documents").insert({
            "filename": filename,
            "category": category,
            "record_type": record_type,
            "keywords": keywords,
            "body_parts": body_parts,
            "summary": summary,
            "page_count": page_count,
            "file_url": file_url,
            "extracted_text": extracted_text,
            "embedding": embedding
        }).execute()

        return {
            "id": response.data[0]["id"],
            "success": True,
            "error": None
        }

    except Exception as e:
        return {
            "id": None,
            "success": False,
            "error": str(e)
        }


def document_exists(filename: str) -> bool:
    """Return whether a document with this filename is already stored."""
    response = supabase.table("documents").select("id").eq("filename", filename).limit(1).execute()
    return bool(response.data)


def get_all_documents() -> dict:
    """
    Fetch all documents from the database, sorted newest first.

    Returns:
        dict with documents list and success
    """
    try:
        response = supabase.table("documents").select(
            "id, filename, category, record_type, keywords, body_parts, summary, file_url, uploaded_at, page_count"
        ).order("uploaded_at", desc=True).execute()

        return {
            "documents": response.data,
            "success": True,
            "error": None
        }

    except Exception as e:
        return {
            "documents": [],
            "success": False,
            "error": str(e)
        }


def delete_document(document_id: str) -> dict:
    """
    Delete a document from the database and its file from storage.
    """
    try:
        # First, fetch the file_url to delete from storage
        doc_resp = supabase.table("documents").select("file_url").eq("id", document_id).execute()
        if doc_resp.data and doc_resp.data[0].get("file_url"):
            file_url = doc_resp.data[0]["file_url"]
            # The URL format is: .../object/public/medical-documents/uploads/filename.pdf
            # We want to extract 'uploads/filename.pdf'
            marker = f"/object/public/{BUCKET_NAME}/"
            if marker in file_url:
                storage_path = file_url.split(marker)[-1]
                supabase.storage.from_(BUCKET_NAME).remove([storage_path])

        # Delete the DB row
        supabase.table("documents").delete().eq("id", document_id).execute()
        return {"success": True, "message": "Record deleted", "error": None}

    except Exception as e:
        return {"success": False, "error": str(e)}


# ── SEARCH ────────────────────────────────────────────────────────────────────

def keyword_search(query: str) -> dict:
    """
    Search documents by keyword.
    Searches across filename, summary and extracted text.

    Args:
        query: search term e.g. "knee"

    Returns:
        dict with matching documents and success
    """
    try:
        response = supabase.table("documents").select(
            "id, filename, category, record_type, keywords, body_parts, summary, file_url, uploaded_at"
        ).or_(
            f"summary.ilike.%{query}%,"
            f"filename.ilike.%{query}%,"
            f"extracted_text.ilike.%{query}%"
        ).execute()

        return {
            "documents": response.data,
            "success": True,
            "error": None
        }

    except Exception as e:
        return {
            "documents": [],
            "success": False,
            "error": str(e)
        }


def semantic_search(embedding: list, match_count: int = 5) -> dict:
    """
    Search documents by semantic similarity using vector embeddings.
    Calls the match_documents function created in Supabase SQL editor.

    Args:
        embedding: vector from embedder.py
        match_count: how many results to return

    Returns:
        dict with matching documents and success
    """
    try:
        response = supabase.rpc("match_documents", {
            "query_embedding": embedding,
            "match_count": match_count
        }).execute()

        return {
            "documents": response.data,
            "success": True,
            "error": None
        }

    except Exception as e:
        return {
            "documents": [],
            "success": False,
            "error": str(e)
        }