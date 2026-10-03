"""
state.py
--------
Shared state passed between LangGraph nodes. Kept as a plain TypedDict
(not a Pydantic model) because LangGraph's StateGraph merges partial
dict updates from each node automatically.
"""
from typing import TypedDict, Dict, Any, List, Optional


class PipelineState(TypedDict, total=False):
    # inputs
    transcript_path: str
    client_name: str
    project_name: str
    domain: str
    supporting_files: List[str]

    # classify
    doc_type: str                      # e.g. "BRD" (extension point for URS/FRS/SOP variants)

    # preprocess
    sections: Dict[str, Any]

    # retrieve
    kb_enriched: Dict[str, List[str]]
    retrieval_backend: str             # "chroma" | "local_tfidf" | "none"

    # generate
    brd_json: Dict[str, Any]

    # validate
    validation_passed: bool
    validation_errors: List[str]
    retry_count: int

    # outputs
    brd_json_path: str
    brd_docx_path: str
    brd_pdf_path: str
