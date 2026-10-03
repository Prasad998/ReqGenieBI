"""
document_loader.py
-------------------
Extracts plain text from the file types in the synthetic DWH corpus, for
ingestion into the knowledge base. Mirrors the existing project's approach
in ingest_doc.py (paragraphs + tables -> markdown) so behavior stays
consistent with documents already flowing through the app, and extends it
to xlsx and image files.

NOTE on images: like the existing ImageIngestor (which embeds an
`[IMAGE: <hash>]` marker rather than performing OCR), this loader does not
run OCR. It uses the manifest title/caption as the indexable text for an
image, which is an honest placeholder -- swap in real OCR/vision
captioning in production if image content itself needs to be searchable.
"""
import os
from docx import Document
import openpyxl


def extract_docx_text(path: str) -> str:
    doc = Document(path)
    output = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if text:
            output.append(text)
    for table in doc.tables:
        rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
        if rows:
            header = rows[0]
            md = " | ".join(header) + "\n" + " | ".join(["---"] * len(header))
            for r in rows[1:]:
                md += "\n" + " | ".join(r)
            output.append("\nExtracted Table:\n" + md)
    return "\n".join(output)


def extract_xlsx_text(path: str) -> str:
    wb = openpyxl.load_workbook(path, data_only=True)
    output = []
    for ws in wb.worksheets:
        output.append(f"Sheet: {ws.title}")
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            continue
        header = [str(c) if c is not None else "" for c in rows[0]]
        output.append(" | ".join(header))
        for row in rows[1:]:
            cells = [str(c) if c is not None else "" for c in row]
            output.append(" | ".join(cells))
    return "\n".join(output)


def extract_image_text(path: str, caption: str = "") -> str:
    """No OCR available offline; index the manifest-provided caption/title instead."""
    return caption or os.path.splitext(os.path.basename(path))[0]


def load_text(file_path: str, caption: str = "") -> str:
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".docx":
        return extract_docx_text(file_path)
    if ext in (".xlsx", ".xls"):
        return extract_xlsx_text(file_path)
    if ext in (".png", ".jpg", ".jpeg"):
        return extract_image_text(file_path, caption)
    raise ValueError(f"Unsupported file type for extraction: {ext}")
