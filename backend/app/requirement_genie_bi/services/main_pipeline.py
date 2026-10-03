"""
main_pipeline.py

END-TO-END BRD PIPELINE (CLEAN & CONTRACT-ALIGNED)

Flow:
Transcript
 → transcript_preprocessing
 → brd_assembler
 → docx_generator
"""

import os
import json
import time
import logging
from datetime import datetime
from typing import Dict, Any

from app.requirement_genie_bi.config.config import settings

logger = logging.getLogger("main_pipeline")
logger.setLevel(logging.INFO)
if not logger.handlers:
    ch = logging.StreamHandler()
    ch.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(ch)


# ----------------------------------------------------------------------
# Timer Decorator
# ----------------------------------------------------------------------
def _stage(label):
    def decorator(fn):
        def wrapper(*args, **kwargs):
            logger.info(f"▶ START STAGE: {label}")
            t0 = time.time()
            try:
                out = fn(*args, **kwargs)
                logger.info(f"✔ END STAGE: {label} — {time.time() - t0:.2f}s")
                return out
            except Exception as e:
                logger.exception(f"❌ FAILED STAGE: {label} — {e}")
                raise
        return wrapper
    return decorator


# ----------------------------------------------------------------------
# MAIN PIPELINE
# ----------------------------------------------------------------------
def run_brd_pipeline_from_transcript(
    transcript_filename: str,
    client_name: str,
    project_name: str,
    domain: str,
) -> Dict[str, Any]:
    """
    Run the full BRD pipeline and generate DOCX.

    Returns:
    {
        brd_json,
        brd_json_path,
        brd_docx_path
    }
    """

    transcript_path = os.path.join(
        settings.INPUT_DIR,
        "CallTranscripts",
        transcript_filename,
    )

    if not os.path.exists(transcript_path):
        raise FileNotFoundError(f"Transcript file not found: {transcript_path}")

    # ================================================================
    # 1. TRANSCRIPT PREPROCESSING
    # ================================================================
    @_stage("transcript_preprocessing")
    def stage_preprocess(path: str):
        from app.requirement_genie_bi.services.transcript_preprocessing import (
            transcript_preprocessing,
        )

        return transcript_preprocessing(path)

    sections = stage_preprocess(transcript_path)

    # ================================================================
    # 1b. KB ENRICHMENT (Phase 2 fix -- previously implemented but never
    # called from this pipeline; see kb_enrichment.py / brd_assembler.py
    # docstrings for the full explanation). Failure here must never break
    # BRD generation -- KB language is reference material, not a
    # dependency -- so it is wrapped and degrades to "no snippets".
    # ================================================================
    @_stage("kb_enrichment")
    def stage_kb_enrich(sections_dict):
        try:
            from app.requirement_genie_bi.services.kb_enrichment import (
                enrich_sections_with_kb,
            )
            return enrich_sections_with_kb(sections_dict)
        except Exception as e:
            logger.warning(f"KB enrichment skipped due to error: {e}")
            return {k: [] for k in sections_dict.keys()}

    kb_enriched = stage_kb_enrich(sections)

    # ================================================================
    # 2. BRD ASSEMBLY (PASS-THROUGH + KB REFERENCE MERGE)
    # ================================================================
    @_stage("brd_assembly")
    def stage_assemble(sections_dict, kb_enriched_dict):
        from app.requirement_genie_bi.services.brd_assembler import (
            assemble_brd,
        )

        project_info = {
            "client_name": client_name,
            "project_name": project_name,
            "domain": domain,
            "version_history": [
                {
                    "version": "1.0",
                    "date": datetime.today().strftime("%d-%m-%Y"),
                    "author": "Prasad Chaudhari",
                    "revision_notes": "First Draft",
                    "reviewed_by": "Prasad Chaudhari",
                    "approved_by": "--",
                }
            ],
        }
        

        return assemble_brd(
            sections=sections_dict,
            project_info=project_info,
            kb_enriched=kb_enriched_dict,
        )

    brd_json = stage_assemble(sections, kb_enriched)

    # ================================================================
    # 3. SAVE BRD JSON
    # ================================================================
    output_dir = os.path.join(settings.BASE_DIR, "output", "brd")
    os.makedirs(output_dir, exist_ok=True)

    json_path = os.path.join(output_dir, f"{project_name}_BRD.json")

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(brd_json, f, indent=2, ensure_ascii=False)

    logger.info("BRD JSON saved → %s", json_path)

    # ================================================================
    # 4. GENERATE DOCX
    # ================================================================
    @_stage("docx_generation")
    def stage_generate_docx(brd_data):
        from app.requirement_genie_bi.services.docx_generator import (
            generate_brd_docx,
        )

        return generate_brd_docx(
            brd_json=brd_data,
            project_info=brd_data.get("project_info", {}),
        )

    docx_path = stage_generate_docx(brd_json)

    # ------------------------------------------------
    # 5. GENERATE PDF (DOCX → PDF)
    # ------------------------------------------------
    from app.requirement_genie_bi.services.pdf_generator import generate_pdf_from_docx

    pdf_path = generate_pdf_from_docx(docx_path)


    logger.info("BRD DOCX generated → %s", docx_path)

    # ================================================================
    # FINAL OUTPUT
    # ================================================================
    return {
        "brd_json": brd_json,
        "brd_json_path": json_path,
        "brd_docx_path": docx_path,
        "brd_pdf_path": pdf_path,
    }


# ----------------------------------------------------------------------
# PUBLIC PIPELINE ENTRY (ROUTER CONTRACT)
# ----------------------------------------------------------------------
def run_pipeline(
    transcript_path: str,
    client_name: str,
    project_name: str,
    domain: str,
    supporting_files: list[str] | None = None,
):
    """
    Adapter for FastAPI router.
    """

    transcript_filename = os.path.basename(transcript_path)

    result = run_brd_pipeline_from_transcript(
        transcript_filename=transcript_filename,
        client_name=client_name,
        project_name=project_name,
        domain=domain,
    )

    return {
        "brd": result["brd_json"],
        "debug": {
            "brd_json_path": result["brd_json_path"],
            "brd_docx_path": result["brd_docx_path"],
            "brd_pdf_path": result["brd_pdf_path"],  # ✅ ADD
            "supporting_files": supporting_files,
        },
    }
