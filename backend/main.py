from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from services import documents
from routers import search, summary
 
app = FastAPI(
    title="MediVault API",
    description="Medical document storage, classification and search",
    version="1.0.0"
)
 
# CORS — allows the React frontend to talk to this backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
 
# register routers
app.include_router(documents.router, prefix="/documents", tags=["Documents"])
app.include_router(search.router, prefix="/search", tags=["Search"])
app.include_router(summary.router, prefix="/summarize-visit", tags=["Summary"])
 
 
@app.get("/")
def health_check():
    return {"status": "MediVault API is running"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)


