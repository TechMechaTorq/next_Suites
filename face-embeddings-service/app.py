import base64
import io
import os
from typing import List, Optional

import cv2
import numpy as np
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

# ---- InsightFace setup ----
# We use FaceAnalysis (retinaface detector + ArcFace embedding) on CPU via onnxruntime
# First run will auto-download models to ~/.insightface
from insightface.app import FaceAnalysis

app = FastAPI(title="face-embeddings-service", version="1.0")

class EmbedIn(BaseModel):
    images: List[str]  # base64-encoded JPEGs

class EmbedOut(BaseModel):
    embedding: List[float]
    dims: int

def _b64_to_bgr(b64: str) -> np.ndarray:
    try:
        raw = base64.b64decode(b64, validate=True)
        arr = np.frombuffer(raw, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError("decode failed")
        return img
    except Exception:
        raise HTTPException(400, "Invalid base64 image")

def _ensure_single_face(face_list):
    if not face_list:
        raise HTTPException(422, "No face detected")
    # pick the largest face (by area)
    def area(f):
        x1, y1, x2, y2 = f.bbox.astype(int)
        return max(0, x2-x1) * max(0, y2-y1)
    return sorted(face_list, key=area, reverse=True)[0]

@app.on_event("startup")
def _load_model():
    # Force CPU provider
    providers = ["CPUExecutionProvider"]
    app.state.faceapp = FaceAnalysis(name="buffalo_l", providers=providers, allowed_modules=["detection","recognition"])
    # size sets internal detector scale; keep 640 for most webcams
    app.state.faceapp.prepare(ctx_id=0, det_size=(640, 640))

@app.get("/health")
def health():
    return {"ok": True}

@app.post("/face/embed", response_model=EmbedOut)
def embed_faces(payload: EmbedIn):
    if not payload.images:
        raise HTTPException(400, "images is empty")

    model: FaceAnalysis = app.state.faceapp
    vecs = []
    for b64 in payload.images:
        img_bgr = _b64_to_bgr(b64)
        faces = model.get(img_bgr)
        face = _ensure_single_face(faces)
        emb = face.normed_embedding  # already L2-normalized (512-d)
        if emb is None or emb.size == 0:
            raise HTTPException(500, "Embedding unavailable")
        vecs.append(emb.astype(np.float32))

    # Average multi-shot embeddings, then L2 normalize again for safety
    mat = np.stack(vecs, axis=0)  # [N, 512]
    mean = mat.mean(axis=0)
    norm = np.linalg.norm(mean) + 1e-9
    fused = (mean / norm).astype(np.float32)

    return {"embedding": fused.tolist(), "dims": int(fused.size)}
