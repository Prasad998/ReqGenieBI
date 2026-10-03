"""
FastAPI entry point for Requirement Genie BI.
"""
import logging
logging.getLogger("python_multipart").setLevel(logging.ERROR)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.requirement_genie_bi.routers.endpoints import router as requirement_genie_router
from app.requirement_genie_bi.routers.rag_router import router as rag_router

app = FastAPI(
    title="Requirement Genie BI Backend",
    description="Backend service for requirement generation and DWH RAG querying.",
    version="1.1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(requirement_genie_router)
app.include_router(rag_router)

@app.on_event("startup")
def startup_event():
    print(">> Requirement Genie BI API started")

@app.get("/")
def health():
    return {"status": "ok", "service": "requirement-genie-bi"}


@app.get("/health")
def health_check():
    """Liveness: process is up and can respond. No dependency checks."""
    return {"status": "ok"}


@app.get("/readiness")
def readiness_check():
    """
    Readiness: are the things this service actually needs available?
    Checks the knowledge_base directory has at least one loadable store
    (Chroma or local fallback) per subject, without doing a full retrieval
    call (keep this cheap -- it may be polled frequently by an
    orchestrator).
    """
    import os
    from app.requirement_genie_bi.config.config import settings

    kb_root = settings.KNOWLEDGE_BASE_DIR
    subjects = []
    if os.path.exists(kb_root):
        for subject in os.listdir(kb_root):
            subject_dir = os.path.join(kb_root, subject)
            has_chroma = os.path.exists(os.path.join(subject_dir, "chroma_db"))
            has_local = os.path.exists(os.path.join(subject_dir, "local_store"))
            if has_chroma or has_local:
                subjects.append({"subject": subject, "backend": "chroma" if has_chroma else "local_tfidf"})

    ready = len(subjects) > 0
    return {
        "status": "ready" if ready else "not_ready",
        "knowledge_base_subjects": subjects,
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
