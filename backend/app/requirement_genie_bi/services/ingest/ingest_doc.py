import os
import json
import hashlib
import time
from datetime import datetime
from docx import Document
from chromadb.config import Settings
from langchain_chroma import Chroma
from langchain.text_splitter import RecursiveCharacterTextSplitter

from app.requirement_genie_bi.config.config import get_azure_embeddings

from app.requirement_genie_bi.utils.logger import setup_logger

# NEW IMPORT — IMAGE HANDLER CLASS
from app.requirement_genie_bi.services.ingest.ingest_image import ImageIngestor

SUPPORTED_EXTENSIONS = ["docx"]
logger = setup_logger("ingest_doc")

# -------------------------------------------------------------------------
# Utils - Sanitize matadata
# -------------------------------------------------------------------------
def sanitize_metadata(md: dict) -> dict:
    clean = {}
    for k, v in md.items():
        if v is None:
            # Skip None values completely
            continue
        if isinstance(v, (str, int, float, bool)):
            clean[k] = v
        else:
            # Convert unsupported types to string
            clean[k] = str(v)
    return clean

# -------------------------------------------------------------------------
# Utils - consistent with Excel, PDF, Image
# -------------------------------------------------------------------------
def file_sha256(path: str) -> str:
    sha = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            sha.update(chunk)
    return sha.hexdigest()


def chunk_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def extract_version_from_filename(filename: str):
    import re
    pattern = r"(v\d+(\.\d+)*)|(rev\d+)"
    match = re.search(pattern, filename.lower())
    return match.group(0) if match else "v1"


# -------------------------------------------------------------------------
# DOCX TEXT EXTRACTION
# -------------------------------------------------------------------------
def extract_docx_text(path: str):
    doc = Document(path)
    output = []

    for para in doc.paragraphs:
        text = para.text.strip()
        if text:
            output.append(text)

    # Handle DOCX tables (convert to Markdown)
    for table in doc.tables:
        rows = []
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            rows.append(cells)

        if rows:
            header = rows[0]
            separator = ["---"] * len(header)
            md = " | ".join(header) + "\n" + " | ".join(separator)
            for r in rows[1:]:
                md += "\n" + " | ".join(r)

            output.append("\nExtracted Table:\n" + md)

    return "\n".join(output)


# -------------------------------------------------------------------------
# CHUNKING
# -------------------------------------------------------------------------
def chunk_text(full_text):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=2000,
        chunk_overlap=300
    )
    return splitter.split_text(full_text)


# -------------------------------------------------------------------------
# STORE — CONSISTENT METADATA SCHEMA
# -------------------------------------------------------------------------
def store_embeddings(subject, subject_kb_dir, file_name, file_path, chunks):
    embeddings = get_azure_embeddings()

    chroma_dir = os.path.join(subject_kb_dir, "chroma_db")
    os.makedirs(chroma_dir, exist_ok=True)


    vector_store = Chroma(
        collection_name=subject,
        embedding_function=embeddings,
        persist_directory=chroma_dir,    # THIS IS ENOUGH
    )


    file_hash = file_sha256(file_path)
    file_version = extract_version_from_filename(file_name)
    source_key = f"{subject}/{file_name}"

    existing = vector_store.get(where={"file_hash": file_hash})
    if existing and existing.get("ids"):
        logger.info(f"Skipping {file_name} — identical DOCX already stored")
        return

    ids, texts, metadatas = [], [], []
    logger.info(f"Embedding {len(chunks)} chunks for {file_name}")

    for idx, chunk in enumerate(chunks):
        cid = chunk_sha256(chunk)

        ids.append(f"{source_key}/{cid}")
        texts.append(chunk)

        raw_md = {
            "subject": subject,
            "document_name": file_name,

            # DOCX hierarchy (if applied later)
            "hierarchy_pointer": None,      # will be removed by sanitization
            "hierarchy_level": None,        # will be removed by sanitization

            "file_hash": file_hash,
            "file_version": file_version,
            "revision": file_version,

            "chunk_index": idx,
            "chunk_hash": cid,

            "upload_timestamp": datetime.utcnow().isoformat(),

            "source": source_key,
            "source_type": "docx"
        }

        # 🔥 sanitize metadata to remove None values
        clean_md = sanitize_metadata(raw_md)
        metadatas.append(clean_md)


    # Batch upload
    for i in range(0, len(texts), 100):
        vector_store.add_texts(
            texts=texts[i:i + 100],
            ids=ids[i:i + 100],
            metadatas=metadatas[i:i + 100]
        )
        time.sleep(0.4)

    logger.info(f"Stored embeddings for: {file_name}")

# -------------------------------------------------------------------------
# MAIN — uses ImageIngestor class for images
# -------------------------------------------------------------------------
def main(subject, file_list, subject_kb_dir):
    ingest_doc(subject, file_list, subject_kb_dir)


def ingest_doc(subject, file_list, subject_kb_dir):
    for file_path in file_list:
        file_name = os.path.basename(file_path)

        try:
            logger.info(f"Processing DOCX: {file_name} for subject '{subject}'")

            # -----------------------------------------------------
            # 1. Extract DOCX text
            # -----------------------------------------------------
            text_content = extract_docx_text(file_path)

            # -----------------------------------------------------
            # 2. Extract + transform images via new class
            # -----------------------------------------------------
            image_descriptors = ImageIngestor.process_docx_images(file_path)

            # Convert image descriptors into markers for embedding
            image_markers = "\n".join(
                [f"[IMAGE: {img_desc['image_hash']}]"
                 for img_desc in image_descriptors]
            )

            # -----------------------------------------------------
            # 3. Combined text for embedding
            # -----------------------------------------------------
            combined = text_content + "\n\n" + image_markers
            chunks = chunk_text(combined)

            # -----------------------------------------------------
            # 4. Store embeddings
            # -----------------------------------------------------
            store_embeddings(
                subject=subject,
                subject_kb_dir=subject_kb_dir,
                file_name=file_name,
                file_path=file_path,
                chunks=chunks
            )

        except Exception as e:
            logger.error(f"Failed processing {file_name}: {e}", exc_info=True)




