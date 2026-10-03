"""
BRD Assembler — TEMPLATE-ALIGNED, CONTRACT-FIRST (PASS-THROUGH)

Responsibilities:
- Assemble FINAL BRD JSON strictly aligned to BRD prompt map
- Consume:
    - preprocessed_sections (from transcript_preprocessing)
    - kb_enriched_sections (from kb_enrichment)
    - project_info
- Perform NO reasoning
- Perform NO normalization
- Perform NO content transformation
"""

from typing import Dict, Any
from datetime import datetime
import logging
from app.requirement_genie_bi.services.transcript_preprocessing import SECTION_SCHEMA_MAP


logger = logging.getLogger("brd_assembler")
logger.setLevel(logging.INFO)

# -------------------------------------------------------------------
# EXPECTED BRD SECTION KEYS (STRICTLY FROM brd_prompt_map)
# -------------------------------------------------------------------
def get_expected_keys():
    keys = []
    for key, schema in SECTION_SCHEMA_MAP.items():
        if schema["type"] == "container":
            keys.extend(schema["children"].keys())
        else:
            keys.append(key)
    return keys




# -------------------------------------------------------------------
# MAIN ASSEMBLER
# -------------------------------------------------------------------
def assemble_brd(
    sections: Dict[str, Any],
    project_info: Dict[str, Any],
    kb_enriched: Dict[str, Any] = None,
) -> Dict[str, Any]:
    """
    Assemble FINAL BRD JSON.

    Input:
      sections: structured section output from transcript_preprocessing
      project_info: client / project metadata
      kb_enriched: OPTIONAL { section_key -> [KB reference snippets] } from
        kb_enrichment.enrich_sections_with_kb(). Previously this parameter
        existed in the docstring/contract but was never actually passed in
        by main_pipeline.py, so retrieval never reached the generated
        document. It is now merged in as a `<section>__kb_reference`
        sibling field per section -- still "no reasoning, no rewriting":
        we attach retrieved language as reference material, we do not
        rewrite the transcript-derived content with it.

    Output:
      Final BRD JSON ready for docx generation
    """

    logger.info("Assembling BRD JSON (pass-through mode, KB-enriched=%s)", bool(kb_enriched))

    brd = {
        "generated_on": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "project_info": project_info or {},
    }

    # STRICT: section -> content only
    for key in get_expected_keys():
        brd[key] = sections.get(key)
        if kb_enriched:
            snippets = kb_enriched.get(key)
            if snippets:
                brd[f"{key}__kb_reference"] = snippets

    logger.info("BRD JSON assembly complete")
    return brd


