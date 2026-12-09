from extractor import extract_text

# open your test PDF as bytes
with open("C:/Users/Sam/medicproject/backend/services/test.pdf", "rb") as f:
    file_bytes = f.read()

result = extract_text(file_bytes)

if result["success"]:
    print(f"✅ Pages: {result['page_count']}")
    print(f"\n--- Extracted text ---\n")
    print(result["text"][:500])
else:
    print(f"❌ Error: {result['error']}")