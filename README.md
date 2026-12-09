# MediVault

MediVault is a personal medical-record workspace for organizing, searching, and summarizing health documents. It combines a React frontend with a FastAPI backend, Supabase storage and database, Groq-powered document classification and summaries, and semantic search using text embeddings.

## Features

- Upload and organize medical documents
- Browse, sort, search, and remove stored records
- Search records by keywords, with semantic search as a fallback
- Generate a visit summary for a selected date range
- Ask questions about a selected document

The upload interface accepts PDF, TXT, DOCX, PNG, JPG, XML, JSON, and CSV files. DOCX and image extraction may require additional Python packages; image extraction also requires Tesseract OCR.

## Requirements

- Python 3.10 or newer
- Node.js and npm
- A Supabase project with the `vector` extension available
- A Groq API key

## Setup

### 1. Configure Supabase

In the Supabase SQL Editor, run [`setup.sql`](setup.sql) to create the documents table, storage bucket, and vector-search function.

The supplied SQL is configured for a local/demo project: it disables row-level security on the documents table and allows public access to the storage bucket. Review and restrict these policies before using real or sensitive records.

### 2. Configure backend credentials

Create `backend/.env` with your own credentials:

```env
SUPABASE_URL=https://YOUR_PROJECT.supabase.co
SUPABASE_KEY=YOUR_SUPABASE_KEY
GROQ_API_KEY=YOUR_GROQ_API_KEY
GROQ_MODEL=llama-3.1-8b-instant
```

`GROQ_MODEL` is optional; the backend uses `llama-3.1-8b-instant` when it is not set. Keep this file private and never commit API secrets.

### 3. Install and start the backend

From the project directory, create and activate a virtual environment, then install the backend dependencies:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

The API is available at `http://127.0.0.1:8000`; interactive API documentation is at `http://127.0.0.1:8000/docs`.

The first backend start may download the `BAAI/bge-small-en-v1.5` embedding model.

### 4. Install and start the frontend

In a second terminal, from the project directory:

```powershell
cd frontend
npm ci
npm run dev
```

Open the local URL printed by Vite. The frontend expects the API at `http://127.0.0.1:8000`.

## Project layout

```text
backend/                      FastAPI application and services
frontend/                     React and Vite application
setup.sql                     Supabase schema, storage policies, and vector search
synthea_sample_data_ccda_latest/ Sample CCDA records
```
