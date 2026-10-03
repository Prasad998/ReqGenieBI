# backend/app/requirement_genie_bi/services/retrieval/document_formatter.py
"""
Lightweight DocumentFormatter (minimal patch)
Provides the small formatting API expected by the UnifiedDocumentBuilder in this repo.
Designed to be defensive and to avoid breaking if the template lacks some styles.
"""

from typing import Optional, Any, Dict
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn

# Default color map (RGBColor objects)
DEFAULT_COLORS = {
    "heading1": RGBColor(0x00, 0x20, 0x60),   # dark blue
    "heading2": RGBColor(0x00, 0x70, 0xC0),   # medium blue
    "heading3": RGBColor(0x44, 0x72, 0xC4),   # light blue
    "body": RGBColor(0x00, 0x00, 0x00),       # black
    "gray": RGBColor(0x80, 0x80, 0x80),
}


class DocumentFormatter:
    """
    Minimal DocumentFormatter compatible with the UnifiedDocumentBuilder in this repo.

    Purpose: provide add_heading, add_paragraph, bullet helper, and table/cell formatting helpers.
    Defensive: all operations use try/except so missing styles won't crash the builder.
    """

    def __init__(self, template_path: Optional[str] = None):
        # colors stores RGBColor objects used by builder
        self.colors = DEFAULT_COLORS.copy()
        # If template_path provided, attempt to extract colors (best-effort)
        if template_path:
            try:
                doc = Document(template_path)
                self.colors = self._extract_template_colors(doc)
            except Exception:
                # fail quietly — we'll keep defaults
                pass

    def _extract_template_colors(self, doc: Document) -> Dict[str, RGBColor]:
        """
        Try to get heading colors from template styles (best-effort).
        Returns a colors dict similar to DEFAULT_COLORS.
        """
        colors = DEFAULT_COLORS.copy()
        try:
            styles = doc.styles
            for style_name, key in [("Heading 1", "heading1"), ("Heading 2", "heading2"), ("Heading 3", "heading3")]:
                if style_name in styles:
                    style = styles[style_name]
                    if hasattr(style, "font") and getattr(style.font, "color", None) and getattr(style.font.color, "rgb", None):
                        colors[key] = style.font.color.rgb
        except Exception:
            # ignore extraction errors
            pass
        return colors

    def extract_and_store_colors(self, doc: Document) -> None:
        """Public method to extract colors from a loaded Document instance."""
        try:
            self.colors = self._extract_template_colors(doc)
        except Exception:
            # no-op on failure
            pass

    def add_heading(self, doc: Document, text: str, level: int = 1):
        """
        Add a styled heading using document's heading styles (defensive).
        Returns the created paragraph.
        """
        try:
            # Use built-in heading method when available (it returns a paragraph)
            para = doc.add_heading(text, level=level)
            # Attempt to style the run (best-effort)
            try:
                run = para.runs[0]
                if level == 1:
                    run.font.color.rgb = self.colors.get("heading1")
                    run.font.size = Pt(18)
                    run.bold = True
                elif level == 2:
                    run.font.color.rgb = self.colors.get("heading2")
                    run.font.size = Pt(15)
                    run.bold = True
                else:
                    run.font.color.rgb = self.colors.get("heading3")
                    run.font.size = Pt(13)
                    run.bold = True
            except Exception:
                pass
            return para
        except Exception:
            # Fallback manual heading
            para = doc.add_paragraph()
            try:
                para.style = f"Heading {level}"
            except Exception:
                pass
            run = para.add_run(text)
            try:
                if level == 1:
                    run.font.size = Pt(18)
                    run.font.bold = True
                    run.font.color.rgb = self.colors.get("heading1")
                elif level == 2:
                    run.font.size = Pt(15)
                    run.font.bold = True
                    run.font.color.rgb = self.colors.get("heading2")
                else:
                    run.font.size = Pt(13)
                    run.font.bold = True
                    run.font.color.rgb = self.colors.get("heading3")
            except Exception:
                pass
            return para

    def add_paragraph(self, doc: Document, text: str, style: str = "Normal", bold_first_word: bool = False):
        """
        Add a paragraph with safe formatting.
        - If `bold_first_word` and there's a colon, bold the part before the colon.
        """
        if not text or str(text).strip() == "":
            para = doc.add_paragraph()
            run = para.add_run("Information not available from available sources.")
            run.italic = True
            try:
                run.font.color.rgb = self.colors.get("gray")
                run.font.size = Pt(11)
            except Exception:
                pass
            para.space_after = Pt(10)
            para.space_before = Pt(4)
            return para

        para = doc.add_paragraph(style=style)
        try:
            if bold_first_word and ":" in text:
                left, right = text.split(":", 1)
                r1 = para.add_run(left + ":")
                r1.bold = True
                r1.font.size = Pt(11)
                r1.font.color.rgb = self.colors.get("heading2")
                r2 = para.add_run(right)
                r2.font.size = Pt(11)
                r2.font.color.rgb = self.colors.get("body")
            else:
                run = para.add_run(text)
                run.font.size = Pt(11)
                run.font.color.rgb = self.colors.get("body")
        except Exception:
            # worst-case: add raw text
            para.text = text
        para.space_after = Pt(8)
        para.space_before = Pt(2)
        para.paragraph_format.first_line_indent = Pt(0)
        try:
            para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        except Exception:
            pass
        return para

    def add_bullet_point(self, doc: Document, text: str):
        """Add a single bullet point paragraph (List Bullet style)."""
        p = doc.add_paragraph(style="List Bullet")
        try:
            run = p.add_run("● " + text)
            run.font.size = Pt(11)
            run.font.color.rgb = self.colors.get("body")
        except Exception:
            p.text = text
        p.space_after = Pt(6)
        p.space_before = Pt(2)
        try:
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        except Exception:
            pass
        return p

    def set_table_borders(self, table: Any, size: int = 8, color: str = "000000") -> None:
        """
        Apply borders to table and cells. Best-effort: if the document or table object doesn't
        support internals, quietly skip.
        """
        try:
            tbl = table._tbl
            tblPr = tbl.tblPr
            if tblPr is None:
                tblPr = OxmlElement("w:tblPr")
                tbl.insert(0, tblPr)
            tblBorders = OxmlElement("w:tblBorders")
            for border_name in ["top", "left", "bottom", "right", "insideH", "insideV"]:
                border = OxmlElement(f"w:{border_name}")
                border.set(qn("w:val"), "single")
                border.set(qn("w:sz"), str(size))
                border.set(qn("w:space"), "0")
                border.set(qn("w:color"), color)
                tblBorders.append(border)
            # replace existing
            for existing in tblPr.findall(qn("w:tblBorders")):
                try:
                    tblPr.remove(existing)
                except Exception:
                    pass
            tblPr.append(tblBorders)
            # apply to cells
            for row in table.rows:
                for cell in row.cells:
                    self._set_cell_borders(cell, size=size, color=color)
        except Exception:
            # skip on any low-level problems
            pass

    def _set_cell_borders(self, cell: Any, size: int = 8, color: str = "000000") -> None:
        """Set borders on an individual table cell (best-effort)."""
        try:
            tc = cell._tc
            tcPr = tc.get_or_add_tcPr()
            tcBorders = OxmlElement("w:tcBorders")
            for edge in ["top", "left", "bottom", "right"]:
                border = OxmlElement(f"w:{edge}")
                border.set(qn("w:val"), "single")
                border.set(qn("w:sz"), str(size))
                border.set(qn("w:space"), "0")
                border.set(qn("w:color"), color)
                tcBorders.append(border)
            # remove existing then append
            for existing in tcPr.findall(qn("w:tcBorders")):
                try:
                    tcPr.remove(existing)
                except Exception:
                    pass
            tcPr.append(tcBorders)
        except Exception:
            pass

    def set_cell_shading(self, cell: Any, fill_color: str) -> None:
        """
        Set cell background color (hex string, without '#').
        Example: set_cell_shading(cell, 'D3D3D3')
        """
        try:
            tc = cell._tc
            tcPr = tc.get_or_add_tcPr()
            shading = tcPr.find(qn("w:shd"))
            if shading is None:
                shading = OxmlElement("w:shd")
                tcPr.append(shading)
            shading.set(qn("w:fill"), fill_color)
            shading.set(qn("w:val"), "clear")
        except Exception:
            pass

    # Helper to set basic column widths (best-effort)
    def set_column_widths(self, table: Any, widths_in_inches: list):
        try:
            from docx.shared import Inches
            for r in table.rows:
                for i, cell in enumerate(r.cells):
                    if i < len(widths_in_inches):
                        try:
                            cell.width = Inches(widths_in_inches[i])
                        except Exception:
                            pass
        except Exception:
            pass
