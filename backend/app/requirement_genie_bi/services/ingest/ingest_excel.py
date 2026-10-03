import os
import re
import time
import hashlib
import pandas as pd
from datetime import datetime
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma

from app.requirement_genie_bi.config.config import get_azure_embeddings

from app.requirement_genie_bi.utils.logger import setup_logger


logger = setup_logger("ingest_excel")

# -------------------------------------------------------------------------
# Sanitization Helper (required by ChromaDB)
# -------------------------------------------------------------------------
def sanitize_metadata(meta: dict) -> dict:
    """Ensure all metadata values are allowed types (str, int, float, bool)."""
    allowed = (str, int, float, bool)
    clean = {}
    for k, v in meta.items():
        if isinstance(v, allowed):
            clean[k] = v
        elif v is None:
            clean[k] = ""
        else:
            clean[k] = str(v)
    return clean


# -------------------------------------------------------------------------
# CLASS-BASED INGESTOR
# -------------------------------------------------------------------------
class ExcelIngestor:
    SUPPORTED_EXTENSIONS = ["xlsx", "xls"]

    # -------------------------------------------------------
    # Helpers
    # -------------------------------------------------------
    def deterministic_id(self, text: str, source_key: str, row_number: int):
        raw = f"{source_key}-{row_number}-{text}".encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    def extract_pointer(self, value: str):
        if not isinstance(value, str):
            return None, None
        value = value.strip()
        if re.match(r"^\d+(\.\d+)*$", value):
            return value, value.count(".") + 1
        return None, None

    def extract_version_from_filename(self, filename: str):
        # More robust version detection
        pattern = r"(v\d+(\.\d+)*)|(rev\d+)"
        match = re.search(pattern, filename.lower())
        return match.group(0) if match else "v1"

    def row_to_markdown(self, row_dict):
        md = ["| Column | Value |", "|--------|--------|"]
        for k, v in row_dict.items():
            md.append(f"| {k} | {v} |")
        return "\n".join(md)

    # -------------------------------------------------------
    # Extract table rows per sheet
    # -------------------------------------------------------
    def extract_table_rows(self, df, sheet_name, file_name, subject):
        # Clean empty values but ensure fill order makes sense
        df = df.replace("", pd.NA)
        df = df.ffill().bfill()
        df = df.fillna("")

        # flatten multi-index headers cleanly
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = [
                "_".join([str(x) for x in col if x]) or "Unnamed"
                for col in df.columns
            ]

        base_table_id = f"tbl_{abs(hash(sheet_name)) % 100000}"

        file_version = self.extract_version_from_filename(file_name)
        upload_ts = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")

        rows = []
        for idx, row in df.iterrows():
            # Ensure row_number is always int and safe
            try:
                safe_row_num = int(idx)
            except:
                safe_row_num = 0

            row_dict = {col: str(row[col]).strip() for col in df.columns}
            pointer, level = self.extract_pointer(row_dict.get(df.columns[0], ""))

            md = self.row_to_markdown(row_dict)

            metadata = {
                "document_name": file_name,
                "sheet": sheet_name,
                "table_id": base_table_id,
                "row_number": safe_row_num,
                "subject": subject,
                "hierarchy_pointer": pointer,
                "hierarchy_level": level,
                "file_version": file_version,
                "revision": file_version,
                "upload_timestamp": upload_ts,
            }

            rows.append((md, metadata))
        return rows

    # -------------------------------------------------------
    # Load Excel → chunks
    # -------------------------------------------------------
    def load_excel_chunks(self, subject, file_list):
        splitter = RecursiveCharacterTextSplitter(chunk_size=2000, chunk_overlap=200)
        all_docs = []

        for path in file_list:
            file_name = os.path.basename(path)
            try:
                xls = pd.ExcelFile(path)
                file_chunks = []

                for sheet in xls.sheet_names:
                    df = xls.parse(sheet, dtype=str).fillna("")
                    row_chunks = self.extract_table_rows(df, sheet, file_name, subject)

                    for md_text, metadata in row_chunks:
                        chunks = splitter.split_text(md_text)
                        for c in chunks:
                            file_chunks.append((c, metadata))

                all_docs.append((file_name, file_chunks))
                logger.info(f"{file_name} → {len(file_chunks)} chunks for subject '{subject}'")

            except Exception as e:
                logger.error(f"Failed processing {file_name}: {e}")

        return all_docs

    # -------------------------------------------------------
    # Embeddings + retry + resume
    # -------------------------------------------------------
    def store_embeddings(self, all_docs, subject, subject_kb_dir):
        if not all_docs:
            logger.info(f"No Excel files to embed for subject '{subject}'.")
            return

        embeddings = get_azure_embeddings()
        chroma_path = os.path.join(subject_kb_dir, "chroma_db")
        os.makedirs(chroma_path, exist_ok=True)

        

        vector_store = Chroma(
            collection_name=subject,
            embedding_function=embeddings,
            persist_directory=chroma_path,    # THIS IS ENOUGH
        )


        # Load existing IDs safely
        try:
            existing_ids = set(vector_store.get(include=["ids"])["ids"])
        except Exception:
            existing_ids = set()

        for file_name, chunk_entries in all_docs:
            source_key = f"{subject}/{file_name}"

            texts, metadatas, ids = [], [], []

            for text, meta in chunk_entries:
                row_id = meta["row_number"]
                doc_id = self.deterministic_id(text, source_key, row_id)

                if doc_id in existing_ids:
                    continue

                meta["source"] = source_key
                texts.append(text)
                metadatas.append(sanitize_metadata(meta))
                ids.append(doc_id)

            if not texts:
                logger.info(f"All chunks already ingested for {file_name}. Skipping.")
                continue

            BATCH = 50
            idx = 0
            total = len(texts)

            while idx < total:
                end = min(idx + BATCH, total)
                t_batch = texts[idx:end]
                m_batch = metadatas[idx:end]
                i_batch = ids[idx:end]

                try:
                    vector_store.add_texts(
                        texts=t_batch,
                        metadatas=m_batch,
                        ids=i_batch,
                    )
                    logger.info(f"{file_name}: stored batch {idx//BATCH + 1}")

                except Exception as e:
                    msg = str(e).lower()
                    if "rate" in msg or "429" in msg or "quota" in msg:
                        logger.warning("Rate limit hit. Retrying after sleep...")
                        time.sleep(15)
                        try:
                            vector_store.add_texts(
                                texts=t_batch, metadatas=m_batch, ids=i_batch
                            )
                        except Exception as e2:
                            logger.error(f"Retry failed: {e2}")
                    else:
                        logger.error(f"Batch error: {e}")

                existing_ids.update(i_batch)
                idx = end
                time.sleep(0.2)

            logger.info(f"Finished embedding: {file_name}")

    # -------------------------------------------------------
    # ENTRY POINT used by ingest_core
    # -------------------------------------------------------
        # -------------------------------------------------------
    # Required by ingest_core (wrapper)
    # -------------------------------------------------------
    def ingest_file(self, subject, file_path, subject_kb_dir):
        """
        Required adapter method for ingest_core.
        Wraps the existing main() logic for a single file.
        """
        return self.main(subject, [file_path], subject_kb_dir)

    def main(self, subject, file_list, subject_kb_dir):
        try:
            docs = self.load_excel_chunks(subject, file_list)
            self.store_embeddings(docs, subject, subject_kb_dir)
        except Exception as e:
            logger.error(f"Excel ingestion failed for subject {subject}: {e}")


# Mandatory for auto-discovery by ingest_core
INGESTOR_CLASS = ExcelIngestor
