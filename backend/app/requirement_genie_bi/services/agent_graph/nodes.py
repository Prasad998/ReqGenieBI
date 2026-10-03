"""
nodes.py
--------
Each node wraps an EXISTING pipeline stage (transcript_preprocessing,
kb_enrichment, brd_assembler, docx/pdf generation) rather than
reimplementing logic -- the point of the agent graph is explicit state,
conditional routing, and a validation/retry loop, not a rewrite.

Why an agent graph here instead of the plain function-call pipeline in
main_pipeline.py?
  - `main_pipeline.py` before this change had NO conditional behavior at
    all (straight-line stages) and no validation step, so retrieval could
    silently be skipped (the kb_enrichment gap) with no way to notice.
  - A graph gives us a validate_node with a real conditional edge (retry
    vs. proceed) and a place to add more branches later (e.g. per-doc-type
    generation) without threading more if/else through main_pipeline.py.
  - Each node is independently unit-testable (see tests/), which the
    monolithic run_brd_pipeline_from_transcript() function was not.

MAX_RETRIES is deliberately small (1): without a real LLM-based repair
step, retrying just re-runs the same deterministic extraction, so more
retries would not change the outcome. A future repair_node that re-prompts
the LLM with the validation errors is the natural next extension.
"""
import logging
from typing import Dict, Any

from app.requirement_genie_bi.services.agent_graph.state import PipelineState

logger = logging.getLogger("agent_graph.nodes")

MAX_RETRIES = 1

# Sections that MUST have non-empty content for a BRD to be considered valid.
REQUIRED_SECTIONS = ["project_background", "project_scope", "business_requirements"]


def classify_node(state: PipelineState) -> Dict[str, Any]:
    """
    Query/document-type classification.

    Currently a thin pass-through (this project only generates BRDs today),
    but it's a real decision point: kept as its own node so routing to
    URS/FRS/SOP-specific section schemas later is a node change, not a
    main_pipeline.py rewrite.
    """
    doc_type = "BRD"
    logger.info(f"[classify] domain={state.get('domain')} -> doc_type={doc_type}")
    return {"doc_type": doc_type}


def preprocess_node(state: PipelineState) -> Dict[str, Any]:
    from app.requirement_genie_bi.services.transcript_preprocessing import transcript_preprocessing
    sections = transcript_preprocessing(state["transcript_path"])
    return {"sections": sections}


def retrieve_node(state: PipelineState) -> Dict[str, Any]:
    """
    Retrieval agent. Wraps kb_enrichment.enrich_sections_with_kb(). Failure
    here must never fail the whole run -- KB language is reference
    material, not a hard dependency (see kb_enrichment.py for the same
    reasoning at the function level).
    """
    try:
        from app.requirement_genie_bi.services.kb_enrichment import enrich_sections_with_kb
        kb_enriched = enrich_sections_with_kb(state["sections"])
        backend = "chroma_or_local"  # load_kb_stores() logs the specific backend per subject
    except Exception as e:
        logger.warning(f"[retrieve] KB enrichment failed, proceeding without it: {e}")
        kb_enriched = {k: [] for k in state["sections"].keys()}
        backend = "none"
    return {"kb_enriched": kb_enriched, "retrieval_backend": backend}


def generate_node(state: PipelineState) -> Dict[str, Any]:
    from app.requirement_genie_bi.services.brd_assembler import assemble_brd
    project_info = {
        "client_name": state["client_name"],
        "project_name": state["project_name"],
        "domain": state["domain"],
    }
    brd_json = assemble_brd(
        sections=state["sections"],
        project_info=project_info,
        kb_enriched=state.get("kb_enriched"),
    )
    return {"brd_json": brd_json}


def validate_node(state: PipelineState) -> Dict[str, Any]:
    """
    Guardrail / verification node. Checks the assembled BRD has non-empty
    content in the sections that matter most, flags missing ones. This is
    intentionally simple (no LLM call) so it's cheap to run on every
    request; a semantic groundedness check (does generated text actually
    match retrieved/transcript evidence) is a documented extension point,
    not implemented here since it needs an LLM call this sandbox can't make.
    """
    brd = state.get("brd_json", {})
    errors = []
    for key in REQUIRED_SECTIONS:
        val = brd.get(key)
        if not val:
            errors.append(f"Missing or empty required section: {key}")

    passed = len(errors) == 0
    if not passed:
        logger.warning(f"[validate] failed: {errors}")
    return {"validation_passed": passed, "validation_errors": errors}


def route_after_validate(state: PipelineState) -> str:
    """Conditional edge: retry preprocessing once on failure, else finish."""
    if state.get("validation_passed"):
        return "finalize"
    if state.get("retry_count", 0) < MAX_RETRIES:
        return "retry"
    logger.warning("[route] validation failed after retry budget exhausted; finalizing anyway with warnings.")
    return "finalize"


def increment_retry_node(state: PipelineState) -> Dict[str, Any]:
    return {"retry_count": state.get("retry_count", 0) + 1}


def finalize_node(state: PipelineState) -> Dict[str, Any]:
    import os
    import json

    brd_json = state["brd_json"]
    from app.requirement_genie_bi.services.docx_generator import generate_brd_docx
    from app.requirement_genie_bi.services.pdf_generator import generate_pdf_from_docx

    output_dir = os.path.join(os.path.dirname(__file__), "..", "..", "output", "brd")
    os.makedirs(output_dir, exist_ok=True)
    json_path = os.path.join(output_dir, f"{state['project_name']}_BRD.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(brd_json, f, indent=2, ensure_ascii=False)

    docx_path = generate_brd_docx(brd_json=brd_json, project_info=brd_json.get("project_info", {}))
    pdf_path = generate_pdf_from_docx(docx_path)

    return {"brd_json_path": json_path, "brd_docx_path": docx_path, "brd_pdf_path": pdf_path}
