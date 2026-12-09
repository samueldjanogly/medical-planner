import pymupdf as fitz
import io
import os
import xml.etree.ElementTree as ET
import json
import csv

try:
    import docx
except ImportError:
    pass
try:
    from PIL import Image
    import pytesseract
except ImportError:
    pass

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".docx", ".png", ".jpg", ".jpeg", ".xml", ".json", ".csv"}


def _extract_xml_text(file_bytes: bytes) -> str:
    """Recursively extract all text content from an XML file."""
    root = ET.fromstring(file_bytes.decode("utf-8", errors="ignore"))
    parts = []
    for elem in root.iter():
        if elem.text and elem.text.strip():
            parts.append(elem.text.strip())
        if elem.tail and elem.tail.strip():
            parts.append(elem.tail.strip())
    return "\n".join(parts)


def extract_text(file_bytes: bytes, filename: str = "") -> dict:
    try:
        ext = os.path.splitext(filename)[1].lower() if filename else ".pdf"
        full_text = ""
        page_count = 1

        if ext == ".txt":
            full_text = file_bytes.decode("utf-8", errors="ignore")

        elif ext == ".docx":
            doc = docx.Document(io.BytesIO(file_bytes))
            full_text = "\n".join([para.text for para in doc.paragraphs])

        elif ext in [".png", ".jpg", ".jpeg"]:
            image = Image.open(io.BytesIO(file_bytes))
            full_text = pytesseract.image_to_string(image)

        elif ext == ".xml":
            full_text = _extract_xml_text(file_bytes)

        elif ext == ".json":
            data = json.loads(file_bytes.decode("utf-8", errors="ignore"))
            full_text = json.dumps(data, indent=2)

        elif ext == ".csv":
            text_io = io.StringIO(file_bytes.decode("utf-8", errors="ignore"))
            reader = csv.reader(text_io)
            rows = [", ".join(row) for row in reader]
            full_text = "\n".join(rows)

        elif ext == ".pdf":
            doc = fitz.open(stream=file_bytes, filetype="pdf")
            page_count = len(doc)
            for page in doc:
                full_text += page.get_text()
            doc.close()

        else:
            return {
                "text": "",
                "page_count": 0,
                "success": False,
                "error": f"Unsupported file type '{ext}'. Supported types: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
            }

        return {
            "text": full_text.strip(),
            "page_count": page_count,
            "success": True,
            "error": None
        }

    except Exception as e:
        return {
            "text": "",
            "page_count": 0,
            "success": False,
            "error": str(e)
        }