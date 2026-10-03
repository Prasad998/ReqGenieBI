import os
import re
import time
import hashlib
import pdfplumber
import fitz  # PyMuPDF
from datetime import datetime
from chromadb.config import Settings
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma

from app.requirement_genie_bi.config.config import get_azure_embeddings

from app.requirement_genie_bi.utils.logger import setup_logger
import logging
logging.getLogger("pdfminer.layout").setLevel(logging.ERROR)
fitz.TOOLS.mupdf_display_errors(False)



logger = setup_logger("ingest_pdf")


# -------------------------------------------------------------------------
# Sanitization Helper (for ChromaDB compatibility)
# -------------------------------------------------------------------------
def sanitize_metadata(meta: dict) -> dict:
    clean = {}
    for k, v in meta.items():
        if isinstance(v, (str, int, float, bool)):
            clean[k] = v
        elif v is None:
            clean[k] = ""
        else:
            clean[k] = str(v)
    return clean


# -------------------------------------------------------------------------
# CLASS-BASED PDF INGESTOR
# -------------------------------------------------------------------------
class PdfIngestor:
    SUPPORTED_EXTENSIONS = ["pdf"]

    # -------------------------------------------------------
    # Utility
    # -------------------------------------------------------
    def file_sha256(self, path: str):
        sha = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                sha.update(chunk)
        return sha.hexdigest()

    def chunk_sha256(self, text: str):
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def extract_version_from_filename(self, name: str):
        match = re.search(r"(v\d+(\.\d+)*)|(rev\d+)", name.lower())
        return match.group(0) if match else "v1"

    # -------------------------------------------------------
    # PDF Extractors
    # -------------------------------------------------------
    def convert_table_to_markdown(self, table):
        if not table:
            return ""
        cleaned = [[str(c or "").strip() for c in row] for row in table]
        header = cleaned[0]
        sep = ["---"] * len(header)
        lines = [" | ".join(header), " | ".join(sep)]
        for row in cleaned[1:]:
            lines.append(" | ".join(row))
        return "\n".join(lines)

    def extract_text_and_tables(self, path):
        final_text = []
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                text = page.extract_text() or ""
                tables = page.extract_tables()
                if tables:
                    for t in tables:
                        md = self.convert_table_to_markdown(t)
                        text += "\n\nExtracted Table:\n" + md + "\n"
                final_text.append(text)
        return "\n".join(final_text)

    def extract_image_markers(self, path):
        doc = fitz.open(path)
        markers = []
        for page_idx, page in enumerate(doc):
            images = page.get_images(full=True)
            for _ in images:
                markers.append(f"[IMAGE FOUND ON PAGE {page_idx + 1}]")
        doc.close()
        return markers

    # -------------------------------------------------------
    # Chunking
    # -------------------------------------------------------
    def chunk_text(self, text: str):
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=2000,
            chunk_overlap=250
        )
        return splitter.split_text(text)

    # -------------------------------------------------------
    # Store Embeddings (retry-safe)
    # -------------------------------------------------------
    def store_embeddings(self, subject, subject_kb_dir, file_name, chunks, file_hash, file_version):
        embeddings = get_azure_embeddings()

        chroma_path = os.path.join(subject_kb_dir, "chroma_db")
        os.makedirs(chroma_path, exist_ok=True)

        vector_store = Chroma(
            collection_name=subject,
            embedding_function=embeddings,
            persist_directory=chroma_path,    # THIS IS ENOUGH
        )



        try:
            existing = set(vector_store.get(include=["ids"])["ids"])
        except:
            existing = set()

        source_key = f"{subject}/{file_name}"

        texts, metadatas, ids = [], [], []

        for idx, chunk in enumerate(chunks):
            cid = self.chunk_sha256(chunk)
            uid = f"{source_key}/{cid}"

            if uid in existing:
                continue

            metadata = sanitize_metadata({
                "subject": subject,
                "document_name": file_name,
                "hierarchy_pointer": "",
                "hierarchy_level": "",
                "file_hash": file_hash,
                "file_version": file_version,
                "revision": file_version,
                "chunk_index": idx,
                "chunk_hash": cid,
                "upload_timestamp": datetime.utcnow().isoformat(),
                "source": source_key,
                "source_type": "pdf"
            })

            ids.append(uid)
            texts.append(chunk)
            metadatas.append(metadata)

        if not texts:
            logger.info(f"All PDF chunks already ingested for {file_name}")
            return

        BATCH = 50
        i = 0

        while i < len(texts):
            end = min(i + BATCH, len(texts))

            try:
                vector_store.add_texts(
                    texts=texts[i:end],
                    metadatas=metadatas[i:end],
                    ids=ids[i:end]
                )
            except Exception as e:
                if "429" in str(e):
                    logger.warning("Rate limit hit → retry after 15 sec")
                    time.sleep(15)
                    try:
                        vector_store.add_texts(
                            texts=texts[i:end],
                            metadatas=metadatas[i:end],
                            ids=ids[i:end]
                        )
                    except Exception as e2:
                        logger.error(f"Retry failed: {e2}")
                        break
                else:
                    logger.error(f"Batch error: {e}")
                    break

            i = end
            time.sleep(0.2)

    # -------------------------------------------------------
    # MAIN entrypoint for ingest_core
    # -------------------------------------------------------
    def ingest_file(self, subject, file_path, subject_kb_dir):
        """Called by ingest_core for each PDF file."""
        return self.main(subject, [file_path], subject_kb_dir)

    def main(self, subject, file_list, subject_kb_dir):
        for file_path in file_list:
            file_name = os.path.basename(file_path)
            logger.info(f"Processing PDF: {file_name} for subject '{subject}'")

            # Extract text, tables, and image markers
            pdf_text = self.extract_text_and_tables(file_path)
            image_markers = "\n".join(self.extract_image_markers(file_path))

            combined_text = pdf_text + "\n\n" + image_markers

            # Chunk text
            chunks = self.chunk_text(combined_text)

            file_hash = self.file_sha256(file_path)
            file_version = self.extract_version_from_filename(file_name)

            # Store embeddings
            self.store_embeddings(
                subject=subject,
                subject_kb_dir=subject_kb_dir,
                file_name=file_name,
                chunks=chunks,
                file_hash=file_hash,
                file_version=file_version,
            )


# Required for ingest_core auto-discovery
INGESTOR_CLASS = PdfIngestor
