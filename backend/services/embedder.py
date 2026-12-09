from sentence_transformers import SentenceTransformer

# Load model ONCE (important for performance)
model = SentenceTransformer("BAAI/bge-small-en-v1.5")

def get_embedding(text: str):
    """
    Convert text into a vector (embedding)
    """
    embedding = model.encode(text)
    return embedding.tolist()

