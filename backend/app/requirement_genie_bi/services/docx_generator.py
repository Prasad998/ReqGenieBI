# backend/app/requirement_genie_bi/services/retrieval/docx_generator.py

"""
DOCX Generator — ORCHESTRATION ONLY

Responsibilities:
- Load BRD template
- Analyze template structure
- Delegate content insertion to UnifiedDocumentBuilder
- Save final DOCX output

This module performs NO content logic and NO formatting.
"""

import os
from datetime import datetime
from typing import Dict, Any, Optional
from docx import Document

from app.requirement_genie_bi.services.template_reader import (
    load_template_structure,
)
from app.requirement_genie_bi.services.unified_document_builder import (
    UnifiedDocumentBuilder,
)

# ------------------------------------------------------------------
# DEFAULT PATHS
# ------------------------------------------------------------------

DEFAULT_TEMPLATE_PATH = os.path.join(
    os.path.dirname(__file__),
    "..", "template", "BRD_Template.docx"
)

OUTPUT_DIR = os.path.join(
    os.path.dirname(__file__),
    "..", "output", "brd_documents"
)


def _ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


# ------------------------------------------------------------------
# MAIN ENTRY POINT
# ------------------------------------------------------------------
def generate_brd_docx(
    brd_json: Dict[str, Any],
    project_info: Dict[str, Any],
    template_path: Optional[str] = None,
    output_dir: Optional[str] = None,
) -> str:
    """
    Generate BRD DOCX strictly following the provided template.

    Inputs:
    - brd_json: Final BRD JSON from brd_assembler
    - project_info: Client / project metadata
    - template_path: Optional override for BRD template
    - output_dir: Optional override for output directory

    Output:
    - Absolute path to generated DOCX
    """

    template_path = template_path or DEFAULT_TEMPLATE_PATH
    output_dir = output_dir or OUTPUT_DIR
    _ensure_dir(output_dir)

    if not os.path.exists(template_path):
        raise FileNotFoundError(f"BRD template not found: {template_path}")

    # --------------------------------------------------------------
    # Load template document
    # --------------------------------------------------------------
    doc = Document(template_path)

    # --------------------------------------------------------------
    # Analyze template structure (headings + tables)
    # --------------------------------------------------------------
    template_structure = load_template_structure(template_path)

    # --------------------------------------------------------------
    # Build document using UnifiedDocumentBuilder
    # --------------------------------------------------------------
    builder = UnifiedDocumentBuilder()

    builder.build_from_template(
        doc=doc,
        template_structure=template_structure,
        brd_json=brd_json,
        client_name=project_info.get("client_name", ""),
        project_name=project_info.get("project_name", ""),
    )

    # --------------------------------------------------------------
    # Save output
    # --------------------------------------------------------------
    client_safe = project_info.get("client_name", "client").replace(" ", "_")
    project_safe = project_info.get("project_name", "project").replace(" ", "_")
    timestamp = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")

    filename = f"BRD_{client_safe}_{project_safe}_{timestamp}.docx"
    output_path = os.path.join(output_dir, filename)

    doc.save(output_path)

    return os.path.abspath(output_path)
