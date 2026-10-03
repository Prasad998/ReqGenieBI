from typing import Dict, List, Any


# ------------------------------------------------------------------
# Central Section Structurer
# ------------------------------------------------------------------
def structure_sections(sections: Dict[str, str]) -> Dict[str, Any]:
    """
    Deterministically structure special BRD sections.
    Non-special sections pass through unchanged.
    """
    structured = dict(sections)

    # -----------------------------
    # PROJECT SCOPE
    # -----------------------------
    if "project_scope" in sections:
        scope = _structure_project_scope(sections.get("project_scope", ""))

        structured["project_objective"] = scope["project_objective_evidence"]
        structured["in_scope"] = scope["in_scope_evidence"]
        structured["out_of_scope"] = scope["out_of_scope_evidence"]

    return structured


# ------------------------------------------------------------------
# Project Scope Structurer (NO LLM)
# ------------------------------------------------------------------
def _structure_project_scope(raw_text: str) -> Dict[str, List[str]]:
    result = {
        "project_objective_evidence": [],
        "in_scope_evidence": [],
        "out_of_scope_evidence": []
    }

    if not raw_text:
        return result

    lines = [l.strip() for l in raw_text.split("\n") if l.strip()]

    for line in lines:
        content = line.split(":", 1)[1].strip() if ":" in line else line.strip()
        text = content.lower()

        # OUT OF SCOPE (highest priority)
        if any(k in text for k in [
            "out of scope",
            "not in scope",
            "excluded",
            "will not be",
            "phase 2",
            "later phase"
        ]):
            result["out_of_scope_evidence"].append(content)
            continue

        # IN SCOPE
        if any(k in text for k in [
            "in scope",
            "will include",
            "is included",
            "part of this project",
            "we will support"
        ]):
            result["in_scope_evidence"].append(content)
            continue

        # OBJECTIVE / PROBLEM STATEMENT
        if any(k in text for k in [
            "challenge",
            "problem",
            "pain point",
            "manual",
            "no central",
            "lack of",
            "difficulty"
        ]):
            result["project_objective_evidence"].append(content)

    return result

