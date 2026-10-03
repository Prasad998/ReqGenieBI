# backend/app/requirement_genie_bi/routers/endpoints.py
# ----------------------------------------------------
# Responsibility:
# - Accept HTTP requests from frontend
# - Persist uploaded transcript files (evidence)
# - Call SINGLE pipeline entry point
# - Return results / file paths
#
# This file MUST NOT contain:
# - LLM calls
# - Knowledge base logic
# - BRD mutation
# - Business intelligence
# ----------------------------------------------------

import os
import re
import uuid
from datetime import datetime

from fastapi import APIRouter, UploadFile, File, Form, Query
from fastapi.responses import JSONResponse, FileResponse

from app.requirement_genie_bi.config.config import settings
from app.requirement_genie_bi.services.main_pipeline import run_pipeline
# from app.requirement_genie_bi.services.document_formatter import generate_brd_docx

router = APIRouter(prefix="/requirement-genie", tags=["Requirement Genie"])


# ------------------------------------------------------------------
# Helper: sanitize original filename
# ------------------------------------------------------------------
def safe_filename(name: str) -> str:
    """
    Remove extension, replace unsafe characters, and limit length.
    """
    name = os.path.splitext(name)[0]
    name = re.sub(r"[^a-zA-Z0-9_-]", "_", name)
    return name[:50]


# ================================================================
# GENERATE BRD FROM TRANSCRIPT
# ================================================================
@router.post("/generate")
async def generate_requirements(
    client_name: str = Form(...),
    project_name: str = Form(...),
    domain: str = Form(...),
    transcript_file: UploadFile = File(...),
    supporting_files: list[UploadFile] | None = File(default=None),  # ✅ NEW
):
    # ------------------------------------------------------------
    # 1. Persist transcript (RAW EVIDENCE)
    # ------------------------------------------------------------
    original_name = transcript_file.filename
    ext = os.path.splitext(original_name)[1]

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    short_uuid = str(uuid.uuid4())[:6]
    clean_name = safe_filename(original_name)

    final_filename = f"{clean_name}__{timestamp}__{short_uuid}{ext}"

    transcript_path = os.path.join(
        settings.INPUT_DIR,
        "CallTranscripts",
        final_filename
    )

    os.makedirs(os.path.dirname(transcript_path), exist_ok=True)

    with open(transcript_path, "wb") as f:
        f.write(await transcript_file.read())


    # ------------------------------------------------------------
    # 2. Persist OPTIONAL supporting files (Excel / Word / PDF)
    # ------------------------------------------------------------
    supporting_file_paths = []

    if supporting_files:
        data_source_dir = os.path.join(settings.INPUT_DIR, "DataSources")
        os.makedirs(data_source_dir, exist_ok=True)

        for file in supporting_files:
            ds_name = safe_filename(file.filename)
            ds_ext = os.path.splitext(file.filename)[1]
    
            ds_filename = f"{ds_name}__{timestamp}__{short_uuid}{ds_ext}"
            ds_path = os.path.join(data_source_dir, ds_filename)
    
            with open(ds_path, "wb") as f:
                f.write(await file.read())

            supporting_file_paths.append(ds_path)


    # ------------------------------------------------------------
    # 2. Run pipeline (SINGLE orchestrator)
    # ------------------------------------------------------------
    result = run_pipeline(
        transcript_path=transcript_path,
        client_name=client_name,
        project_name=project_name,
        domain=domain,
        supporting_files=supporting_file_paths,  # ✅ NEW
    )

    # ------------------------------------------------------------
    # 4. Return response
    # ------------------------------------------------------------
    return {
        "status": "success",
        "transcript_file": final_filename,
        "supporting_files": [
            os.path.basename(p) for p in supporting_file_paths
        ],
        "brd": result["brd"],
        "debug": result["debug"],
        "docx_file": result["debug"]["brd_docx_path"],
    }



# ================================================================
# DOWNLOAD GENERATED FILE (BRD / PDF etc.)
# ================================================================
from fastapi.responses import FileResponse
import mimetypes
import os

@router.get("/download")
def download_file(path: str = Query(...)):
    if not os.path.exists(path):
        return JSONResponse(
            {"status": "error", "message": "File not found"},
            status_code=404
        )

    mime_type, _ = mimetypes.guess_type(path)
    mime_type = mime_type or "application/octet-stream"

    headers = {}

    # 🔑 CRITICAL PART
    if mime_type == "application/pdf":
        headers["Content-Disposition"] = f'inline; filename="{os.path.basename(path)}"'
    else:
        headers["Content-Disposition"] = f'attachment; filename="{os.path.basename(path)}"'

    return FileResponse(
        path,
        media_type=mime_type,
        headers=headers
    )

