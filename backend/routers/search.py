from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from services.embedder import get_embedding
from services.database import keyword_search, semantic_search
 
router = APIRouter()
 
 
class SearchRequest(BaseModel):
    query: str
 
 
@router.post("/")
def search_documents(request: SearchRequest):
    """
    Hybrid search — combines keyword and semantic search.
    Search "knee" and find documents mentioning patella, ACL, meniscus etc.
    """
 
    query = request.query.strip()
 
    if not query:
        raise HTTPException(status_code=400, detail="Search query cannot be empty")
 
    # 1. keyword search — finds exact and partial matches
    keyword_results = keyword_search(query)
 
    # Prefer direct matches for precise searches such as a patient's name.
    combined = []
    if keyword_results["success"] and keyword_results["documents"]:
        for doc in keyword_results["documents"]:
            doc["match_type"] = "keyword"
            combined.append(doc)
    else:
        # Use semantic search only when no direct text match exists.
        query_embedding = get_embedding(query)
        semantic_results = semantic_search(query_embedding, match_count=5)
        if semantic_results["success"]:
            for doc in semantic_results["documents"]:
                # The vector RPC always returns nearest neighbors, even for
                # unrelated queries. Keep only meaningful similarities.
                if doc.get("similarity", 0) >= 0.70:
                    doc["match_type"] = "semantic"
                    combined.append(doc)
 
    return {
        "query": query,
        "total": len(combined),
        "results": combined
    }