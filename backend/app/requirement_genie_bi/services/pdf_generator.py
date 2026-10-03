import os
from docx2pdf import convert
import logging

logger = logging.getLogger("pdf_generator")


def generate_pdf_from_docx(docx_path: str) -> str:
    """
    Convert a DOCX file to PDF.
    Returns the generated PDF path.
    """
    if not os.path.exists(docx_path):
        raise FileNotFoundError(f"DOCX not found: {docx_path}")

    pdf_path = docx_path.replace(".docx", ".pdf")

    # Skip if already exists
    if os.path.exists(pdf_path):
        return pdf_path

    try:
        convert(docx_path, pdf_path)
        logger.info("PDF generated → %s", pdf_path)
        return pdf_path
    except Exception as e:
        logger.exception("Failed to generate PDF")
        raise
