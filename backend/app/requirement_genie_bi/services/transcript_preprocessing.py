"""
Transcript Preprocessing Utilities

Purpose:
- Load transcript from disk
- Preserve raw evidence
- Perform controlled LLM-based normalization
- Extract TOP-LEVEL BRD sections
- Produce STRUCTURED BRD JSON (paragraphs / bullets / tables)

This module contains NO orchestration logic.
"""

import os
from typing import Dict, List, Any
from docx import Document
from typing import Optional
import pandas as pd


from app.requirement_genie_bi.config.config import get_azure_llm
from app.requirement_genie_bi.utils.logger import setup_logger
from app.requirement_genie_bi.prompts.prompts import *

logger = setup_logger("transcript_preprocessing")

SECTION_SCHEMA_MAP: Dict[str, Dict[str, Any]] = {

    # 2. PROJECT BACKGROUND
    "project_background": {"type": "paragraphs"},

    # 3. DEFINITIONS AND ACRONYMS
    "definitions_and_acronyms": {
        "type": "table",
        "schema": "acronym_definition",
        "columns": ["Acronym", "Definition"],
    },

    # 4. PROJECT SCOPE
    "project_scope": {"type": "paragraphs"},
    "in_scope": {"type": "bullets"},
    "out_of_scope": {"type": "bullets"},

    # 5. DATA SETS AND OTHER INPUTS
    "data_sets_and_other_inputs": {"type": "tables"},



    # 6. BUSINESS RULES SPECIFICATION
    "business_rules_specification": {
        "type": "table",
        "schema": "bi_business_rules",
        "columns": [
            "Requirement Number",
            "Business Domain / Subject Area",
            "Dashboard Name / Report Name",
            "Business Objective",
            "KPI / Metric Name",
            "KPI Definition",
        ],
    },

    # 7. BUSINESS REQUIREMENTS (CONTAINER)
    "business_requirements": {
        "type": "container",
        "children": {
            "business_req_detailed_functionality": {
                "type": "table",
                "schema": "detailed_functionality",
                "columns": [
                    "User Story",
                    "Business Rules / Transformation",
                    "KPIs",
                    "Acceptance Criteria",
                ],
            },
            "business_req_workflows_roles": {"type": "paragraphs"},
            "business_req_look_and_feel": {"type": "paragraphs"},
            "business_req_technical": {"type": "bullets"},
            "business_req_non_functional": {"type": "bullets"},
            "business_req_slas": {"type": "bullets"},
            "business_req_privacy_security": {"type": "bullets"},
            "business_req_end_user_info": {"type": "paragraphs"},
        },
    },

    # 8. ASSUMPTIONS, DEPENDENCIES & CONSTRAINTS (CONTAINER)
    "assumptions_dependencies_constraints": {
        "type": "container",
        "children": {
            "assumptions": {"type": "bullets"},
            "dependencies": {"type": "bullets"},
            "constraints": {"type": "bullets"},
        },
    },

    # 9. QUALITY ASSURANCE
    "quality_assurance": {"type": "bullets"},
    "acceptance_testing_plan": {"type": "bullets"},

    # 10. KEY DELIVERABLES AND THEIR LAYOUT
    "key_deliverables_and_layout": {"type": "bullets"},

    # 11. PRODUCTION CALENDAR / DEPLOYMENT AND MAINTENANCE
    "production_calendar_and_maintenance": {"type": "paragraphs"},

    # 12. KEY SLAs / PERFORMANCE MEASURES
    "key_slas_or_performance_measures": {"type": "bullets"},
}

# -------------------------------------------------------------------
# Canonical BRD Section Prompt Map
# -------------------------------------------------------------------
BRD_PROMPT_MAP: Dict[str, str] = {
    "project_background": project_background_prompt,
    "definitions_and_acronyms": definitions_and_acronyms_prompt,
    "project_scope": project_scope_prompt,
    "in_scope": in_scope_prompt,
    "out_of_scope": out_of_scope_prompt,
    "data_sets_and_other_inputs": data_sets_and_other_inputs_prompt,
    "business_rules_specification": business_rules_specification_prompt,
    "business_req_detailed_functionality": detailed_functionality_prompt,
    "business_req_workflows_roles": workflows_roles_prompt,
    "business_req_look_and_feel": look_and_feel_prompt,
    "business_req_technical": technical_requirements_prompt,
    "business_req_non_functional": non_functional_prompt,
    "business_req_slas": slas_prompt,
    "business_req_privacy_security": privacy_security_prompt,
    "business_req_end_user_info": end_user_info_prompt,
    "acceptance_testing_plan": acceptance_testing_plan_prompt,
    "key_deliverables_and_layout": key_deliverables_prompt,
    "production_calendar_and_maintenance": production_calendar_prompt,
    "dependencies": dependencies_prompt,
    "constraints": constraints_prompt,
    "quality_assurance": quality_assurance_prompt,
    "key_slas_or_performance_measures": key_slas_or_performance_measures_prompt,
}

_CLEANING_SAFETY_PREFIX = """ You are performing TRANSCRIPT NORMALIZATION ONLY. NON-NEGOTIABLE RULES: 1. Do NOT add, infer, or invent any information. 2. Do NOT remove facts, intent, or meaning. 3. Do NOT summarize, paraphrase, or rephrase ideas. 4. Do NOT merge sentences spoken by different speakers. 5. Do NOT change the order of statements. 6. Preserve speaker labels EXACTLY as provided. 7. Preserve all business terms, numbers, dates, and references verbatim. ALLOWED OPERATIONS ONLY: - Remove filler words when they add no meaning. - Fix broken spacing and line breaks. - Correct obvious grammar errors without altering meaning. - Split run-on sentences ONLY if meaning is preserved. OUTPUT RULES: - Plain text only. - Each line format: <Speaker>: <Sentence> - No bullets, headings, JSON, or numbering. """

# helper 

def split_intro_and_items(lines: List[str]):
    if not lines:
        return None, []

    first = lines[0].strip().lower()

    intro_triggers = (
        "the following",
        "below are",
        "this section",
        "listed below"
    )

    if first.startswith(intro_triggers):
        return lines[0], lines[1:]

    return None, lines

# -------------------------------------------------------------------
# Load transcript from DOCX / TXT
# -------------------------------------------------------------------
def load_transcript(path: str) -> str:
    if not os.path.exists(path):
        raise FileNotFoundError(f"Transcript not found: {path}")

    if path.lower().endswith(".docx"):
        doc = Document(path)
        text = "\n".join(p.text.strip() for p in doc.paragraphs).strip()
    else:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            text = f.read().strip()

    if not text:
        raise RuntimeError("Transcript file is empty.")

    return text


# -------------------------------------------------------------------
# Controlled LLM Cleaning (RAW IS PRESERVED)
# -------------------------------------------------------------------
def clean_transcript_with_llm(raw_transcript: str) -> str:
    try:
        llm = get_azure_llm(temperature=0)
        prompt = (
            _CLEANING_SAFETY_PREFIX
            + "\n\n"
            + transcript_cleaning.format(
                raw_transcript=raw_transcript[:15000]
            )
        )

        resp = llm.invoke(prompt)
        cleaned = resp.content.strip() if hasattr(resp, "content") else str(resp).strip()
        return cleaned or raw_transcript

    except Exception as e:
        logger.error(f"[TRANSCRIPT CLEANING FAILED] {e}")
        return raw_transcript


# -------------------------------------------------------------------
# INTERNAL PARSERS (STRUCTURE ENFORCEMENT)
# -------------------------------------------------------------------
def _parse_paragraphs(text: str) -> List[str]:
    return [p.strip() for p in text.split("\n") if p.strip()]


def _parse_bullets(text: str) -> List[str]:
    return [l.strip("-• ").strip() for l in text.split("\n") if l.strip()]


def _parse_acronym_table(text: str) -> List[List[str]]:
    rows = []
    for line in text.split("\n"):
        if "-" in line:
            left, right = line.split("-", 1)
            rows.append([left.strip(), right.strip()])
    return rows
def _parse_pipe_table(text: str) -> List[List[str]]:
    """
    Parses pipe-delimited tables with optional intro line.
    """
    rows = []
    lines = [l.strip() for l in text.split("\n") if l.strip()]

    if len(lines) < 2:
        return rows

    # 🔥 Skip intro sentence if present
    if "|" not in lines[0] and "|" in lines[1]:
        lines = lines[1:]

    if len(lines) < 2:
        return rows

    header_cols = [c.strip() for c in lines[0].split("|")]

    for line in lines[1:]:
        if "|" not in line:
            continue

        cells = [c.strip() for c in line.split("|")]

        if len(cells) != len(header_cols):
            continue

        rows.append(cells)

    return rows

# ------------------------------------------------------------------
# Parse uploaded supporting data source (Excel / Word)
# ------------------------------------------------------------------
# ------------------------------------------------------------------
# Smart relevance detection (restored from old version)
# ------------------------------------------------------------------
def _is_relevant_data_source(columns: List[str], rows: List[List[str]]) -> bool:
    keywords = {
        "table", "tables",
        "view", "views",
        "data", "dataset", "source",
        "t_name", "v_name",
        "kpi", "metric"
    }

    for col in columns:
        col_norm = col.lower().replace(" ", "_")
        if any(k in col_norm for k in keywords):
            return True

    for row in rows:
        for cell in row:
            cell_norm = str(cell).lower()
            if any(k in cell_norm for k in keywords):
                return True

    return False


# ------------------------------------------------------------------
# Parse uploaded supporting data source (Excel / Word)
# RESTORED intelligent behavior
# ------------------------------------------------------------------
def parse_data_source_file(path: str) -> Optional[Dict[str, Any]]:

    logger.info(f"[DATA SOURCE PARSER] Attempting to parse: {path}")

    if not os.path.exists(path):
        return None

    path_lower = path.lower()
    tables = []

    # ==========================================================
    # EXCEL SUPPORT — MULTI SHEET (RESTORED)
    # ==========================================================
    if path_lower.endswith(".xlsx"):

        sheets = pd.read_excel(path, sheet_name=None)

        for sheet_name, df in sheets.items():

            if df.empty:
                continue

            df = df.dropna(how="all")

            if df.empty:
                continue

            columns = [str(c).strip() for c in df.columns]
            rows = df.fillna("").astype(str).values.tolist()

            # 🔥 RESTORED relevance detection
            if not _is_relevant_data_source(columns, rows):
                logger.info(f"Skipping non-relevant Excel sheet: {sheet_name}")
                continue

            tables.append({
                "title": sheet_name,
                "columns": columns,
                "rows": rows,
            })

    # ==========================================================
    # WORD SUPPORT (RESTORED)
    # ==========================================================
    elif path_lower.endswith(".docx"):

        doc = Document(path)

        for idx, table in enumerate(doc.tables):

            if len(table.rows) < 2:
                continue

            columns = [cell.text.strip() for cell in table.rows[0].cells]
            rows = [
                [cell.text.strip() for cell in row.cells]
                for row in table.rows[1:]
            ]

            if not _is_relevant_data_source(columns, rows):
                logger.info(f"Skipping non-relevant Word table #{idx}")
                continue

            tables.append({
                "title": f"Word_Table_{idx+1}",
                "columns": columns,
                "rows": rows,
            })

    else:
        return None

    if not tables:
        logger.info("No relevant data source tables found.")
        return None

    # Maintain compatibility with your NEW structure
    return {
        "type": "tables",
        "schema": "data_sets_and_other_inputs",
        "tables": tables,
    }


def get_flat_section_schema():
    flat = {}

    for key, schema in SECTION_SCHEMA_MAP.items():
        if schema["type"] == "container":
            for child_key, child_schema in schema["children"].items():
                flat[child_key] = child_schema
        else:
            flat[key] = schema

    return flat



# -------------------------------------------------------------------
# Extract TOP-LEVEL BRD Sections (STRUCTURED)
# -------------------------------------------------------------------
def extract_brd_sections(
    cleaned_transcript: str,
    prompt_map: Dict[str, str],
) -> Dict[str, Dict[str, Any]]:

    llm = get_azure_llm(temperature=0)
    sections: Dict[str, Dict[str, Any]] = {}
    
    for section_key, schema in SECTION_SCHEMA_MAP.items():

        if schema["type"] == "container":
            sections[section_key] = {
                "type": "container",
                "children": list(schema["children"].keys())
            }
            continue

    FLAT_SCHEMA = get_flat_section_schema()
    
    for section_key, section_prompt in prompt_map.items():
        
        logger.info(f"{section_key=} schema={SECTION_SCHEMA_MAP.get(section_key)}")
        
        if section_key == "data_sets_and_other_inputs":
            continue

        schema = FLAT_SCHEMA.get(section_key)

        if not schema:
            continue

        try:
            prompt = sub_section_extraction.format(
                subsection_details=section_prompt,
                transcript=cleaned_transcript[:15000],
            )

            resp = llm.invoke(prompt)
            raw_output = (
                resp.content.strip()
                if hasattr(resp, "content")
                else str(resp).strip()
            )

            section_type = schema["type"]

            if section_type == "paragraphs":
                sections[section_key] = {
                    "type": "paragraphs",
                    "content": _parse_paragraphs(raw_output),
                }

            elif section_type == "bullets":
                parsed = _parse_bullets(raw_output)
                intro, items = split_intro_and_items(parsed)
                
                sections[section_key] = {
                    "type": "bullets",
                    "intro": intro,
                    "items": items,
                }

            elif section_type == "table":
                if schema["schema"] == "acronym_definition":
                    rows = _parse_acronym_table(raw_output)
                elif schema["schema"] in ("bi_business_rules", "detailed_functionality","data_sources"):
                    rows = _parse_pipe_table(raw_output)
                else:
                    rows = []

                sections[section_key] = {
                    "type": "table",
                    "schema": schema["schema"],
                    "columns": schema["columns"],
                    "rows": rows,
                }


            logger.info(f"[SECTION STRUCTURED] {section_key}")

        except Exception as e:
            logger.error(f"[SECTION ERROR: {section_key}] → {e}")
            sections[section_key] = {
                "type": schema["type"],
                "content": [],
            }
            
    for k, v in sections.items():
        logger.info(f"[FINAL SECTION] {k} → {v.get('type')}")
    

    return sections


# -------------------------------------------------------------------
# STAGE 1 — PUBLIC ENTRY POINT
# -------------------------------------------------------------------
def transcript_preprocessing(
    path: str,
    supporting_files: Optional[List[str]] = None,
) -> Dict[str, Dict[str, Any]]:

    """
    Stage 1: Transcript Preprocessing

    Output format:
    {
      section_key: {
        type: "paragraphs" | "bullets" | "table",
        content / rows / columns
      }
    }
    """

    logger.info("▶ Running transcript_preprocessing")

    raw_transcript = load_transcript(path)
    cleaned_transcript = clean_transcript_with_llm(raw_transcript)

    sections = extract_brd_sections(
        cleaned_transcript=cleaned_transcript,
        prompt_map=BRD_PROMPT_MAP,
    )

    logger.info("✔ transcript_preprocessing complete")

    # ------------------------------------------------------------
    # Override DATA SETS AND OTHER INPUTS from supporting files
    # ------------------------------------------------------------
    sections.setdefault("data_sets_and_other_inputs", None)
    if supporting_files:
        for file_path in supporting_files:
            parsed = parse_data_source_file(file_path)
            if parsed:
                sections["data_sets_and_other_inputs"] = parsed
                logger.info(
                    "DATA SETS AND OTHER INPUTS populated from Excel (authoritative)"
                )
                break

    return sections
