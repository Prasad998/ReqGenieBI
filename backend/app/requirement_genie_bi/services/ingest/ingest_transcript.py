import os
import json
import re
from typing import Dict, List
from docx import Document

from app.requirement_genie_bi.config.config import get_azure_llm
from app.requirement_genie_bi.utils.logger import setup_logger
from app.requirement_genie_bi.prompts.prompts import *

# ✅ NEW IMPORT
from app.requirement_genie_bi.services.ingest.section_structurer import structure_sections

logger = setup_logger("ingest_transcript")


# -------------------------------------------
# Load .docx transcript
# -------------------------------------------
def load_transcript_docx(path: str) -> str:
    try:
        doc = Document(path)
        text = "\n".join(p.text.strip() for p in doc.paragraphs).strip()
        if not text:
            raise RuntimeError("Transcript file empty.")
        return text
    except Exception as e:
        raise RuntimeError(f"Failed to load .docx file → {e}")


# -------------------------------------------
# Clean transcript with LLM (safe)
# -------------------------------------------
_CLEANING_SAFETY_PREFIX = """
You are cleaning a transcript ONLY for filler words and formatting.
Do NOT add new information, remove facts, or summarize.
Preserve original meaning.
"""

def clean_transcript_with_llm(raw_transcript: str) -> str:
    try:
        llm = get_azure_llm(temperature=0)
        prompt = _CLEANING_SAFETY_PREFIX + "\n\n" + transcript_cleaning.format(
            raw_transcript=raw_transcript[:15000]
        )
        resp = llm.invoke(prompt)
        cleaned = resp.content.strip()
        return cleaned or raw_transcript
    except Exception as e:
        logger.error(f"[CLEANING ERROR] {e}")
        return raw_transcript


# -------------------------------------------
# BRD subsection extraction
# -------------------------------------------
def extract_brd_sections_from_transcript(transcript: str, prompt_map: Dict[str, str]) -> dict:
    llm = get_azure_llm(temperature=0)
    results = {}

    for section, template_text in prompt_map.items():
        try:
            prompt = sub_section_extraction.format(
                subsection_details=template_text,
                transcript=transcript[:15000]
            )
            resp = llm.invoke(prompt)
            out = (resp.content if hasattr(resp, "content") else str(resp)).strip()
            print("praful_section_name:", section) 
            print("section_detail:",out) 
            
            # ❌ DO NOT use heuristic fallback for project_scope
            if len(out) < 5 and section != "project_scope":
                out = heuristic_extract_section(transcript, section)

            results[section] = out

        except Exception as e:
            logger.error(f"[EXTRACT ERROR '{section}'] → {e}")
            results[section] = ""

    return results


# Simple fallback extraction
def heuristic_extract_section(transcript: str, section_name: str) -> str:
    pattern = section_name.replace("_", " ").lower()
    matches = [l for l in transcript.split("\n") if pattern in l.lower()]
    return "\n".join(matches[:5]) if matches else ""


# -------------------------------------------
# Convert text → structured statements
# -------------------------------------------
_sentence_boundary_regex = re.compile(r"(?<!\b[A-Z])(?<=[.!?])\s+(?=[A-Z])")

def safe_sentence_split(text: str) -> List[str]:
    parts = _sentence_boundary_regex.split(text)
    return [p.strip() for p in parts if p.strip() and len(p.strip()) > 1]

def section_text_to_cleaned_statements(section_text: str, default_speaker="User"):
    if not section_text:
        return []
    
    statements = []
    lines = [l.strip() for l in section_text.split("\n") if l.strip()]

    for line in lines:
        match = re.match(r"^([A-Za-z0-9_\- ]+)\s*:\s*(.*)$", line)
        speaker = match.group(1).strip() if match else default_speaker
        content = match.group(2).strip() if match else line

        for sent in safe_sentence_split(content):
            statements.append({
                "statement_text": sent,
                "speaker": speaker,
                "is_requirement": False,
                "type": None,
                "entities": [],
                "confidence": 0.5
            })

    return statements


# -------------------------------------------
# BRD extraction prompt map
# -------------------------------------------
brd_prompt_map = {
    "project_background": project_background_prompt,
    "definitions_and_acronyms": definitions_and_acronyms_prompt,
    "project_scope": project_scope_prompt,
    "data_sets_and_other_inputs": data_sets_and_other_inputs_prompt,
    "business_rules_specification": business_rules_specification_prompt,
    "business_requirements": business_requirements_prompt,
    "assumptions_dependencies_constraints": assumptions_dependencies_constraints_prompt,
    "quality_assurance": quality_assurance_prompt,
    "key_deliverables_and_layout": key_deliverables_and_layout_prompt,
    "production_calendar": production_calendar_prompt,
    "key_slas_or_performance_measures": key_slas_or_performance_measures_prompt,
}


# -------------------------------------------
# Main ingest entrypoint
# -------------------------------------------
def ingest_transcript(path: str):
    raw = load_transcript_docx(path)
    cleaned = clean_transcript_with_llm(raw)

    # Step A2 — Extract raw sections
    sections = extract_brd_sections_from_transcript(cleaned, brd_prompt_map)

    # Step A3 — STRUCTURE special sections (Project Scope)
    sections = structure_sections(sections)

    statements = {
        sec: section_text_to_cleaned_statements(txt)
        for sec, txt in sections.items()
        if isinstance(txt, str)  # structured lists are skipped
    }

    return {
        "cleaned_transcript": cleaned,
        "brd_sections": sections,
        "statements": statements
    }


# -------------------------------------------
# DEV CLI
# -------------------------------------------
if __name__ == "__main__":
    test_path = r"app/requirement_genie_bi/services/ingest/sample_BRD_Transcript.docx"
    print(json.dumps(ingest_transcript(test_path), indent=2))
