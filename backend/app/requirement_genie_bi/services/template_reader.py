# template_reader.py
"""
Template reader / analyzer for BRD template.
Produces a template_structure with:
- sections_ordered: list of normalized keys in template order
- headings_map: normalized_key -> paragraph object
- tables_map: normalized_table_key -> table obj
- meta: metadata like template_path, template_hash
"""
import os
import json
import hashlib
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime
import logging
from docx import Document

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# helper 

def map_heading_to_section_key(text: str) -> str | None:
    t = text.lower()

    if "project background" in t:
        return "project_background"
    if "definitions" in t and "acronyms" in t:
        return "definitions_and_acronyms"
    if "project scope" in t:
        return "project_scope"
    if t.strip().startswith("in scope"):
        return "in_scope"
    if "out of scope" in t:
        return "out_of_scope"
    if "data sets" in t:
        return "data_sets_and_other_inputs"
    if "business rules" in t:
        return "business_rules_specification"

    if "detailed functionality" in t:
        return "business_req_detailed_functionality"
    if "workflow" in t:
        return "business_req_workflows_roles"
    if "look" in t and "feel" in t:
        return "business_req_look_and_feel"
    if "technical requirement" in t:
        return "business_req_technical"
    if "non-functional" in t:
        return "business_req_non_functional"
    if "service level" in t or "sla" in t:
        return "business_req_slas"
    if "privacy" in t or "security" in t:
        return "business_req_privacy_security"
    if "end user" in t:
        return "business_req_end_user_info"

    if "assumptions" in t:
        return "assumptions"
    if "dependencies" in t:
        return "dependencies"
    if "constraints" in t:
        return "constraints"

    if "quality assurance" in t:
        return "quality_assurance"
    if "acceptance testing" in t:
        return "acceptance_testing_plan"
    if "key deliverables" in t:
        return "key_deliverables_and_layout"
    if "production calendar" in t or "deployment" in t:
        return "production_calendar_and_maintenance"
    if "key sla" in t or "performance measures" in t:
        return "key_slas_or_performance_measures"

    return None



# ------ Normalization helpers ------
def _normalize_section(text: str) -> str:
    if not text:
        return ""
    import re
    txt = text.lower().strip()
    txt = re.sub(r'[^a-z0-9\s]', '', txt)
    txt = re.sub(r'\s+', '_', txt)
    return txt

def _normalize_table_header(text: str) -> str:
    if not text:
        return ""
    return "".join(ch.lower() for ch in text if ch.isalnum())

# ------ Template Analyzer ------
class TemplateAnalyzer:
    def __init__(self, template_path: Optional[str] = None):
        self.template_path = Path(template_path) if template_path else None
        self.cache_dir = Path(__file__).parent.parent / "cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_file = self.cache_dir / "template_structure.json"

    def _find_template(self) -> Path:
        if self.template_path and self.template_path.exists():
            return self.template_path
        # fallback search: repo template folder
        candidates = list(Path(__file__).parent.parent.glob("template/*.docx"))
        if not candidates:
            raise FileNotFoundError("No .docx template found under ./template")
        latest = max(candidates, key=lambda p: p.stat().st_mtime)
        return latest

    def _compute_hash(self, path: Path) -> str:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()

    def analyze(self, template_path: Optional[str] = None, force_refresh: bool = False) -> Dict[str, Any]:
        path = Path(template_path) if template_path else self._find_template()
        accessed = path
        t_hash = self._compute_hash(accessed)

        # Try cache
        if not force_refresh and self.cache_file.exists():
            try:
                cached = json.loads(self.cache_file.read_text(encoding="utf-8"))
                if cached.get("template_hash") == t_hash:
                    logger.info("Using cached template structure") 
                    return cached
            except Exception:
                pass

        # Open document and scan headings + tables
        doc = Document(accessed)
        headings = []
        for idx, para in enumerate(doc.paragraphs):
            style_name = getattr(para.style, "name", "") or ""
            if style_name.startswith("Heading"):
                try:
                    level = int(style_name.replace("Heading", "").strip())
                except Exception:
                    level = 1
                headings.append({"index": idx, "level": level, "text": para.text.strip(), "normalized": _normalize_section(para.text)})

        # Build sections_ordered from headings (preserve top-level order; include subsections)
        sections_ordered: List[str] = []
        # prefer heading levels 1 and 2 for top-level ordering (but include 3 if present)
        for h in headings:
            nk = h["normalized"]
            if nk and nk not in sections_ordered:
                sections_ordered.append(nk)

        # Analyze tables: build normalized table keys using first-row cell texts
        tables_info = []
        tables_map = {}
        for i, table in enumerate(doc.tables):
            header_texts = [c.text.strip() for c in (table.rows[0].cells if table.rows else [])]
            norm_key = "|".join(sorted(_normalize_table_header(t) for t in header_texts if t))
            if not norm_key:
                norm_key = f"table_index_{i}"
            tables_info.append({"index": i, "rows": len(table.rows), "cols": len(table.columns) if table.rows else 0, "header_preview": header_texts})
            tables_map[norm_key] = {"index": i, "header_texts": header_texts}

        structure = {
            "template_path": str(path),
            "accessed_path": str(accessed),
            "template_name": path.name,
            "template_hash": t_hash,
            "analyzed_at": datetime.utcnow().isoformat(),
            "headings": headings,
            "sections_ordered": sections_ordered,
            "tables_info": tables_info,
            "tables_map": tables_map,
        }

        try:
            self.cache_file.write_text(json.dumps(structure, indent=2), encoding="utf-8")
            logger.info("Template structure cached")
        except Exception:
            logger.debug("Unable to write template cache")

        return structure
# ------ Public helper to load template structure (SAFE VERSION) ------
def load_template_structure(template_path: str, force_refresh: bool = False) -> Dict[str, Any]:
    analyzer = TemplateAnalyzer(template_path)
    struct = analyzer.analyze(template_path=template_path, force_refresh=force_refresh)

    # IMPORTANT:
    # We do NOT store Paragraph objects here.
    # We only store paragraph INDICES.
    headings_map = {}
    for h in struct.get("headings", []):
        idx = h.get("index")
        text = h.get("text", "")
        if not isinstance(idx, int):
            continue

        # 🔑 canonical mapping (business_req_*)
        mapped = map_heading_to_section_key(text)
        if mapped:
            headings_map[mapped] = idx
            continue

        # fallback: keep normalized heading for legacy sections
        nk = h.get("normalized")
        if nk:
            headings_map[nk] = idx
    

    # Tables: store table indices as well
    tables_map = {}
    for info in struct.get("tables_info", []):
        idx = info.get("index")
        header_texts = info.get("header_preview", [])
        norm_key = "|".join(sorted(_normalize_table_header(t) for t in header_texts if t))
        if not norm_key:
            norm_key = f"table_index_{idx}"
        if isinstance(idx, int):
            tables_map[norm_key] = idx

    template_structure = {
        "meta": {
            "template_path": struct.get("template_path"),
            "accessed_path": struct.get("accessed_path"),
            "template_name": struct.get("template_name"),
            "template_hash": struct.get("template_hash"),
            "analyzed_at": struct.get("analyzed_at"),
        },
        "sections_ordered": struct.get("sections_ordered", []),
        "headings_map": headings_map,   # normalized_key -> paragraph INDEX
        "tables_map": tables_map,       # normalized_key -> table INDEX
    }

    return template_structure

