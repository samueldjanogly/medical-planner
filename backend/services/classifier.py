import hashlib
import json
import os
from pathlib import Path
from dotenv import load_dotenv
#from google import genai
from services.embedder import get_embedding
from groq import Groq

# Load environment variables from the backend folder.
env_path = os.path.join(os.path.dirname(__file__), "..", ".env")
load_dotenv(dotenv_path=env_path)

#api_key = os.getenv("GENAI_API_KEY") or os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
#client = genai.Client(api_key=api_key)
api_key = os.getenv("GROQ_API_KEY")
client = Groq(api_key=api_key)
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")

CACHE_DIR = Path(os.path.join(os.path.dirname(__file__), "..", "cache"))
CACHE_FILE = CACHE_DIR / "classifier_cache.json"
CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _cache_key(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _load_cache() -> dict:
    if not CACHE_FILE.exists():
        return {}
    try:
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _save_cache(cache: dict):
    CACHE_FILE.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")


def _normalize_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    return [str(value)]


def classify_record(text: str) -> dict:
    cache = _load_cache()
    key = _cache_key(text)
    
    if key in cache:
        cached_data = cache[key]
        if "embedding" not in cached_data or not cached_data["embedding"]:
            cached_data["embedding"] = get_embedding(text)
            _save_cache(cache)
        return cached_data

    prompt = f"""
You are a medical record classification system.

Return ONLY valid JSON in this format:
{{
  "category": "",
  "record_type": "",
  "keywords": [],
  "body_parts": [],
  "date": null,
  "summary": ""
}}

RULES:

1. category:
- One medical specialty only (e.g. Cardiology, Orthopedics, Radiology, Neurology)

2. record_type:
- The modality or type of record (e.g. X-Ray, MRI, Clinical Note, Lab Result, Discharge Summary)

3. keywords:
- Important searchable terms
- Include symptoms, diagnoses, procedures, injuries, medications
- Must help retrieval in search queries

4. body_parts:
- Anatomical locations mentioned in the text
- Be specific (e.g. Knee, Left Knee, Femur, ACL, Heart, Lung)
- Do NOT repeat generic terms unnecessarily

5. date:
- Extract the main clinical event date
- Format: YYYY-MM-DD
- If not found: null

6. summary:
- Provide a short clinical summary of the medical record
- One or two concise sentences

IMPORTANT:
- Return ONLY JSON
- No explanations
- No markdown
- No extra text

Medical record:
{text}
"""

    try:
        embedding = get_embedding(text)
        
        response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0
        )

        raw = response.choices[0].message.content
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            cleaned = raw.replace("```json", "").replace("```", "").strip()
            data = json.loads(cleaned)

        if not isinstance(data, dict):
            raise ValueError("Classifier returned unexpected JSON structure")

        data["category"] = data.get("category", "") or ""
        data["record_type"] = data.get("record_type", "") or ""
        data["keywords"] = _normalize_list(data.get("keywords"))
        data["body_parts"] = _normalize_list(data.get("body_parts"))
        data["date"] = data.get("date")
        data["summary"] = data.get("summary", "") or ""
        data["embedding"] = embedding
        data["success"] = True
        data["error"] = None

        cache[key] = data
        _save_cache(cache)

        return data

    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "category": "",
            "record_type": "",
            "keywords": [],
            "body_parts": [],
            "date": None,
            "summary": "",
            "embedding": []
        }
