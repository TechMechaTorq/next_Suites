import os, base64, requests

EMBED_URL = os.environ.get("FACE_EMBED_API", "http://127.0.0.1:9000/face/embed")

def _to_b64(jpeg_bytes: bytes) -> str:
    return base64.b64encode(jpeg_bytes).decode("ascii")

def compute_embedding(jpeg_list):
    if not isinstance(jpeg_list, (list, tuple)) or not jpeg_list:
        raise ValueError("jpeg_list must be a non-empty list of JPEG bytes")
    payload = {"images": [_to_b64(b) for b in jpeg_list]}
    r = requests.post(EMBED_URL, json=payload, timeout=30)
    r.raise_for_status()
    data = r.json()
    emb = data.get("embedding")
    if not emb: raise RuntimeError("No embedding returned")
    return emb
