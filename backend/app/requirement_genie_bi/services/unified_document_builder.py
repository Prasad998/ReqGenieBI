# unified_document_builder.py

import logging
from typing import Dict, Any
from docx import Document
from docx.shared import Pt, Inches
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from copy import deepcopy
from app.requirement_genie_bi.services.transcript_preprocessing import *


LOG = logging.getLogger(__name__)
LOG.setLevel(logging.INFO)


class UnifiedDocumentBuilder:
    """
    Template-mutation-only document builder.

    Responsibilities:
    - Replace global placeholders
    - Insert structured BRD content under existing headings
    - Respect section.type (paragraphs | bullets | table)
    """

    # --------------------------------------------------
    # ENTRY POINT
    # --------------------------------------------------
    def build_from_template(
        self,
        doc: Document,
        template_structure: Dict[str, Any],
        brd_json: Dict[str, Any],
        client_name: str,
        project_name: str,
    ) -> None:
        LOG.info("Building BRD document from template")
        
        self._replace_global_placeholders(doc, client_name, project_name)
        self._fill_sections(doc, template_structure, brd_json)
        self._fill_version_history(doc, template_structure, brd_json)

        LOG.info("BRD document build complete")

    # --------------------------------------------------
    # GLOBAL PLACEHOLDERS
    # --------------------------------------------------
    def _replace_global_placeholders(self, doc, client_name, project_name):
        from docx.oxml.ns import qn
        from datetime import datetime

        today = datetime.today().strftime("%d-%m-%Y")

        replacements = {
            "clientname": client_name,
            "projectname": project_name,
            "ddmmyyyy": today,
        }

        def normalize(text: str) -> str:
            return text.replace("<", "").replace(">", "").replace(" ", "").lower()

        def replace_text(text: str) -> str:
            norm = normalize(text)
            for k, v in replacements.items():
                if k in norm:
                    return v
            return text.replace("<", "").replace(">", "")

        for p in doc.paragraphs:
            new = replace_text(p.text)
            if new != p.text:
                p.text = new

        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for p in cell.paragraphs:
                        new = replace_text(p.text)
                        if new != p.text:
                            p.text = new

        for section in doc.sections:
            for hf in [section.header, section.footer]:
                for p in hf.paragraphs:
                    new = replace_text(p.text)
                    if new != p.text:
                        p.text = new

        for el in doc.element.iter():
            if el.tag == qn("w:t") and el.text:
                new = replace_text(el.text)
                if new != el.text:
                    el.text = new

    # --------------------------------------------------
    # SECTION FILLING
    # --------------------------------------------------
    def _fill_sections(self, doc, template_structure, brd_json):
        headings_map = template_structure.get("headings_map", {})

        SECTION_KEY_MAP = {
            "project_background": "project_background",
            "definitions_and_acronyms": "definitions_and_acronyms",
            "project_scope": "project_scope",
            "in_scope": "in_scope",
            "out_of_scope": "out_of_scope",
            "data_sets_and_other_inputs": "data_sets_and_other_inputs",
            "business_rules_specification": "business_rules_specification",

            "business_req_detailed_functionality": "business_req_detailed_functionality",
            "business_req_workflows_roles": "business_req_workflows_roles",
            "business_req_look_and_feel": "business_req_look_and_feel",
            "business_req_technical": "business_req_technical",
            "business_req_non_functional": "business_req_non_functional",
            "business_req_slas": "business_req_slas",
            "business_req_privacy_security": "business_req_privacy_security",
            "business_req_end_user_info": "business_req_end_user_info",

            "assumptions": "assumptions",
            "dependencies": "dependencies",
            "constraints": "constraints",

            "quality_assurance": "quality_assurance",
            "acceptance_testing_plan": "acceptance_testing_plan",
            "key_deliverables_and_layout": "key_deliverables_and_layout",
            "production_calendar_and_maintenance": "production_calendar_and_maintenance",
            "key_slas_or_performance_measures": "key_slas_or_performance_measures",
        }
        
            
        LOG.info(f"[HEADINGS MAP KEYS] {list(headings_map.keys())}")

        # 🔑 Process in reverse document order
        ordered = sorted(
            SECTION_KEY_MAP.items(),
            key=lambda x: headings_map.get(x[0], -1),
            reverse=True
        )
        
        for template_key, json_key in ordered:
            heading_idx = headings_map.get(template_key)
            if heading_idx is None:
                continue

            section = brd_json.get(json_key)
            if not section:
                continue
            
            schema = SECTION_SCHEMA_MAP.get(json_key)

            if schema and schema["type"] == "container":
                continue  # do NOT insert content under parent
            
            if template_key == "definitions_and_acronyms":
                self._replace_instruction_block(
                    doc, heading_idx, section, skip_insert=True
                )
                self._fill_definitions_table(doc, template_structure, section)

            elif template_key == "business_req_detailed_functionality":
                # DO NOT INSERT ANY CONTENT
                # self._replace_instruction_block(
                #     doc, heading_idx, section, skip_insert=True
                # )
                self._fill_detailed_functionality_table(doc, template_structure, section)

            elif template_key == "business_rules_specification":
                self._replace_instruction_block(
                    doc, heading_idx, section, skip_insert=True
                )
                self._fill_business_rules_table(doc, template_structure, section)

            else:
                self._replace_instruction_block(doc, heading_idx, section)


    def _get_heading_level(self, paragraph):
        try:
            style = paragraph.style.name or ""
            if style.startswith("Heading"):
                return int(style.replace("Heading", "").strip())
        except Exception:
            pass
        return None
    

    # --------------------------------------------------
    # REMOVE TEMPLATE TEXT & INSERT CONTENT
    # --------------------------------------------------
    def _replace_instruction_block(self, doc, heading_idx, section, skip_insert=False):
        paragraphs = doc.paragraphs

        if heading_idx >= len(paragraphs):
            LOG.warning("Heading index out of range, skipping section")
            return

        anchor = paragraphs[heading_idx]

        # Remove EVERYTHING after heading until next heading
        remove_idxs = []
        i = heading_idx + 1

        while i < len(paragraphs):
            p = paragraphs[i]
            style = p.style.name if p.style else ""
            if style.startswith("Heading"):
                break
            remove_idxs.append(i)
            i += 1

        # Remove from bottom up
        for idx in reversed(remove_idxs):
            p = paragraphs[idx]._element
            p.getparent().remove(p)

        if not skip_insert:
            self._insert_section_after(anchor, section)

    # --------------------------------------------------
    # INSERT SECTION CONTENT (SCHEMA-AWARE)
    # --------------------------------------------------
    def _insert_section_after(self, para, section):
        last = para
        section_type = section.get("type")

        if section_type == "paragraphs":
            for p in section.get("content", []):
                last = self._insert_paragraph_after(last, p)

        elif section_type == "bullets":
            intro = section.get("intro")
            if intro:
                last = self._insert_paragraph_after(last, intro)
                
            for item in section.get("items", []):
                last = self._insert_paragraph_after(last,item,style="List Bullet")

        elif section_type == "tables":
            for table in section.get("tables", []):
                source = table.get("source")
                if source:
                    last = self._insert_paragraph_after(
                        last,
                        str(source),
                        style="Caption"
                    )
        
                last = self._insert_table_after(
                    last,
                    table.get("columns", []),
                    table.get("rows", []),
                )



#  definitions and acronyms table 

    def _fill_definitions_table(self, doc, template_structure, section):
        rows_data = section.get("rows", [])
        if not rows_data:
            return

        tables_map = template_structure.get("tables_map", {})

        def normalize(text: str) -> str:
            return (text or "").strip().lower()

        def set_cell(cell, value):
            para = cell.paragraphs[0]
            if para.runs:
                para.runs[0].text = value
            else:
                para.add_run(value)

        for key, idx in tables_map.items():
            # Identify the Definitions table
            if "acronym" in key or "definition" in key:
                table = doc.tables[idx]

                # --------------------------------------------------
                # STEP 1: Locate the "Term | Definition" divider row
                # --------------------------------------------------
                stop_row_idx = None
                for i, row in enumerate(table.rows):
                    c1 = normalize(row.cells[0].text)
                    c2 = normalize(row.cells[1].text)

                    if c1 == "term" and c2 == "definition":
                        stop_row_idx = i
                        break

                if stop_row_idx is None:
                    # Safety: do nothing if structure is unexpected
                    LOG.warning("Term/Definition divider row not found — skipping fill")
                    return

                # --------------------------------------------------
                # STEP 2: Fill only rows ABOVE the divider
                # (row 0 = Acronym header)
                # --------------------------------------------------
                write_row_idx = 1  # start after Acronym header

                for acronym, desc in rows_data:
                    if write_row_idx >= stop_row_idx:
                        # Do NOT overwrite Term section
                        break

                    row = table.rows[write_row_idx]
                    set_cell(row.cells[0], acronym)
                    set_cell(row.cells[1], desc)

                    write_row_idx += 1

                break

    # ==================================================
    # BUSINESS RULES TABLE (FIXED)
    # ==================================================
    
    def _fill_business_rules_table(self, doc, template_structure, section):
        rows_data = section.get("rows", [])
        if not rows_data:
            return
    
        tables_map = template_structure.get("tables_map", {})
    
        for key, idx in tables_map.items():
            if "requirementnumber" in key and "kpimetricname" in key:
                table = doc.tables[idx]
    
                write_row_idx = 1  # start after header

                for row_data in rows_data:
                    if write_row_idx >= len(table.rows):
                        break  # 🚨 NEVER add rows

                    row = table.rows[write_row_idx]
                    for col_idx, value in enumerate(row_data):
                        para = row.cells[col_idx].paragraphs[0]
                        para.clear()
                        run = para.add_run(str(value))
                        run.font.size = Pt(10)

                    write_row_idx += 1

                break   


    # detailed_funcitonality 

    def _fill_detailed_functionality_table(self, doc, template_structure, section):
        rows_data = section.get("rows", [])
        if not rows_data:
            LOG.info("No rows for detailed functionality")
            return

        tables_map = template_structure.get("tables_map", {})

        for key, idx in tables_map.items():
            normalized = key.replace("|", "")

            if (
                "userstory" in normalized
                and "businessrules" in normalized
                and "kpi" in normalized
                and "acceptance" in normalized
            ):
                table = doc.tables[idx]
                LOG.info("✅ Found Detailed Functionality table")

                write_row_idx = 1  # after header

                for row_data in rows_data:
                    if write_row_idx >= len(table.rows):
                        LOG.warning("Reached end of template rows — stopping fill")
                        break

                    row = table.rows[write_row_idx]

                    for col_idx, value in enumerate(row_data):
                        para = row.cells[col_idx].paragraphs[0]
                        para.clear()
                        para.add_run(str(value)).font.size = Pt(10)

                    write_row_idx += 1

                return

        LOG.error("❌ Detailed Functionality table not found in template")

        # --------------------------------------------------
        # LOW-LEVEL HELPERS
    # --------------------------------------------------
    
    def _insert_paragraph_after(self, paragraph, text, style=None):
        """
        Safely insert a paragraph after `paragraph`, breaking any list/numbering
        context inherited from headings.
        """
        parent = paragraph._parent  # _Body
        body = parent._body         # CT_Body (this IS the XML element)

        # Create new paragraph at end
        p = parent.add_paragraph()

        # Move it to the correct position (right after anchor)
        body.remove(p._p)
        body.insert(body.index(paragraph._p) + 1, p._p)

        # HARD RESET: break numbering / list inheritance
        if style:
            p.style = style
        else:
            p.style = "Normal"

        run = p.add_run(str(text))
        run.font.size = Pt(11)

        return p


    def _insert_table_after(self, anchor, columns, rows):
        
        parent = anchor._parent

        # Create table with explicit width
        table = parent.add_table(
            rows=1,
            cols=len(columns),
            width=Inches(6.5)  # safe default page width
        )

        table.style = "Table Grid"

        # Header row
        hdr_cells = table.rows[0].cells
        for idx, col in enumerate(columns):
            hdr_cells[idx].text = str(col)

        # Data rows
        for row in rows:
            row_cells = table.add_row().cells
            for idx, cell in enumerate(row):
                row_cells[idx].text = str(cell)

            # Move table XML right after the anchor paragraph
        anchor._p.addnext(table._tbl)

        # --------------------------------------------------
        # VERSION HISTORY (OPTIONAL)
        # --------------------------------------------------
    def _fill_version_history(self, doc, template_structure, brd_json):
        tables_map = template_structure.get("tables_map", {})
        history = brd_json.get("project_info", {}).get("version_history", [])

        if not history:
            return

        def set_cell(cell, value):
            para = cell.paragraphs[0]
            if para.runs:
                para.runs[0].text = value
            else:
                para.add_run(value)

        for key, idx in tables_map.items():
            if "version" in key:
                table = doc.tables[idx]

                if len(table.rows) < 2:
                    return

                row = table.rows[1]
                data = history[0]

                set_cell(row.cells[0], data.get("version", ""))
                set_cell(row.cells[1], data.get("date", ""))
                set_cell(row.cells[2], data.get("author", ""))
                set_cell(row.cells[3], data.get("revision_notes", ""))
                set_cell(row.cells[4], data.get("reviewed_by", ""))
                set_cell(row.cells[5], data.get("approved_by", ""))

                break

