from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from services.database import supabase
from services.classifier import GROQ_MODEL, client  # reusing Groq client

router = APIRouter()

class SummaryRequest(BaseModel):
    start_date: str
    end_date: str
    category_filter: Optional[str] = None

@router.post("/")
def summarize_visit(request: SummaryRequest):
    try:
        # Query database for documents between start_date and end_date based on uploaded_at
        query = supabase.table("documents").select("extracted_text, filename, uploaded_at, category, record_type, summary").gte("uploaded_at", f"{request.start_date}T00:00:00Z").lte("uploaded_at", f"{request.end_date}T23:59:59Z")
        
        if request.category_filter:
            query = query.eq("category", request.category_filter)
            
        response = query.execute()
        
        docs = response.data
        if not docs:
            return {
                "success": True,
                "summary": "No documents found for this date range.",
                "doc_count": 0,
                "date_range": f"{request.start_date} to {request.end_date}"
            }
            
        combined_text = "\n\n--- NEXT DOCUMENT ---\n\n".join(
            [f"Filename: {d['filename']}\nText: {d.get('extracted_text', '')}" for d in docs]
        )
        
        # Guard against context window limit (rough estimation)
        if len(combined_text) > 20000:
            combined_text = combined_text[:20000] + "\n... [TRUNCATED FOR LENGTH]"
            
        prompt = f"""
You are a medical assistant tasked with creating a complete clinical summary (Hospital Passport) from a batch of medical records spanning {request.start_date} to {request.end_date}.

Below is the concatenated text of {len(docs)} medical document(s). 
Generate a clear, structured summary containing exactly these four sections:
1. Primary Concerns & Diagnoses
2. Procedures & Tests Conducted
3. Active Medications & Prescriptions
4. Actionable Follow-up Instructions

Include all relevant findings from the records without limiting the response to one page. Keep the formatting clean, professional, and concise. Do NOT include markdown blocks like ```markdown

Medical Records:
{combined_text}
"""
        
        try:
            groq_resp = client.chat.completions.create(
                model=GROQ_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
                timeout=20
            )
            summary_text = (groq_resp.choices[0].message.content or "").strip()
        except Exception:
            summary_text = ""

        if not summary_text:
            summary_text = "\n\n".join(
                [
                    f"{doc['filename']}\n"
                    f"Category: {doc.get('category') or 'Uncategorized'}\n"
                    f"Record type: {doc.get('record_type') or 'Medical record'}\n"
                    f"Summary: {doc.get('summary') or 'No stored summary available.'}"
                    for doc in docs
                ]
            )
        
        return {
            "success": True,
            "summary": summary_text,
            "doc_count": len(docs),
            "date_range": f"{request.start_date} to {request.end_date}"
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
