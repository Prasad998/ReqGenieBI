"""
ingest_core_class.py

Class-based ingestion orchestrator with parallel file-level processing and backward compatibility
for function-style ingestors.

Place in:
    backend/app/requirement_genie_bi/services/ingest/ingest_core_class.py

Run from backend/:
    python -m app.requirement_genie_bi.services.ingest.ingest_core_class
"""

import os
import importlib
import traceback
import json
import hashlib
from typing import Dict, List, Any, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock

from app.requirement_genie_bi.config.config import settings
from app.requirement_genie_bi.utils.logger import setup_logger

DRY_RUN = True

logger = setup_logger("ingest_core")

# === Config ===
MAX_WORKERS = int(os.getenv("INGEST_MAX_WORKERS", "4"))  # parallel files
SKIP_MODULE_FILES = {"ingest_core.py", "ingest_core_bkp.py", "ingest_core_class.py"}
INGEST_PREFIX = "ingest_"

# -------------------------
# Small utility helpers
# -------------------------
def compute_sha(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fp:
        for chunk in iter(lambda: fp.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()

def sanitize_metadata(meta: dict) -> dict:
    """Ensure metadata contains only primitives supported by Chroma (str/int/float/bool)."""
    safe = {}
    for k, v in (meta or {}).items():
        if isinstance(v, (str, int, float, bool)):
            safe[k] = v
        elif v is None:
            safe[k] = ""
        else:
            # fallback to stable string representation
            try:
                safe[k] = str(v)
            except Exception:
                safe[k] = ""
    return safe

# -------------------------
# Ingestor abstraction
# -------------------------
class IngestorBase:
    """
    Base class for ingestors. New ingestors should inherit this class and implement:
      - SUPPORTED_EXTENSIONS: list[str]
      - ingest_file(self, subject: str, file_path: str, subject_kb_dir: str) -> None
    """

    SUPPORTED_EXTENSIONS: List[str] = []

    def ingest_file(self, subject: str, file_path: str, subject_kb_dir: str) -> None:
        raise NotImplementedError("ingest_file must be implemented by subclass")


class FunctionIngestorAdapter(IngestorBase):
    """
    Adapter wrapping legacy modules exposing:
        - SUPPORTED_EXTENSIONS
        - main(subject, files, subject_kb_dir)
    This adapter implements ingest_file() by calling main with a single-file list.
    """
    def __init__(self, module):
        self.module = module
        self.SUPPORTED_EXTENSIONS = getattr(module, "SUPPORTED_EXTENSIONS", [])

    def ingest_file(self, subject: str, file_path: str, subject_kb_dir: str) -> None:
        # call legacy main with single-file list
        try:
            # some modules expect list[str] as second arg
            self.module.main(subject, [file_path], subject_kb_dir)
        except Exception:
            # bubble up to caller; caller will catch and log
            raise

# -------------------------
# Dynamic discovery
# -------------------------
def discover_ingestors() -> Dict[str, IngestorBase]:
    """
    Discover ingestor modules under services/ingest.
    Accepts modules exposing:
      - SUPPORTED_EXTENSIONS + main(...) (adapted)
      - OR a module attribute INGESTOR_CLASS that is a subclass of IngestorBase
    Returns mapping: extension (without dot, lowercased) -> IngestorBase instance
    """
    registry: Dict[str, IngestorBase] = {}
    base_path = os.path.join(settings.BASE_DIR, "services", "ingest")

    if not os.path.exists(base_path):
        logger.error(f"Ingest folder not found: {base_path}")
        return registry

    for file in os.listdir(base_path):
        if not file.startswith(INGEST_PREFIX) or not file.endswith(".py"):
            continue
        if file in SKIP_MODULE_FILES:
            continue

        module_name = file[:-3]
        module_path = f"app.requirement_genie_bi.services.ingest.{module_name}"
        try:
            module = importlib.import_module(module_path)
        except Exception as e:
            logger.error(f"Failed importing {module_path}: {e}")
            logger.debug(traceback.format_exc())
            continue

        ingestor_instance: Optional[IngestorBase] = None

        # priority 1: module provides INGESTOR_CLASS (class object)
        if hasattr(module, "INGESTOR_CLASS"):
            try:
                cls = getattr(module, "INGESTOR_CLASS")
                ingestor_instance = cls() if callable(cls) else None
            except Exception as e:
                logger.error(f"Failed instantiating INGESTOR_CLASS in {module_name}: {e}")
                logger.debug(traceback.format_exc())

        # priority 2: module already provides a class inheriting IngestorBase
        if ingestor_instance is None:
            # try to find a class in module that subclasses IngestorBase
            for attr in dir(module):
                obj = getattr(module, attr)
                try:
                    if isinstance(obj, type) and issubclass(obj, IngestorBase) and obj is not IngestorBase:
                        ingestor_instance = obj()
                        break
                except Exception:
                    continue

        # priority 3: function style module with SUPPORTED_EXTENSIONS + main()
        if ingestor_instance is None and hasattr(module, "SUPPORTED_EXTENSIONS") and hasattr(module, "main"):
            ingestor_instance = FunctionIngestorAdapter(module)

        if ingestor_instance is None:
            logger.warning(f"Ingestor {module_name} ignored: no INGESTOR_CLASS, no subclass, no SUPPORTED_EXTENSIONS+main()")
            continue

        exts = getattr(ingestor_instance, "SUPPORTED_EXTENSIONS", []) or []
        for ext in exts:
            key = ext.lower().lstrip(".")
            registry[key] = ingestor_instance

        logger.info(f"Loaded ingestor: {module_name} → {exts}")

    if registry:
        logger.info(f"Ingestor registry ready: {list(set(registry.keys()))}")
    else:
        logger.warning("No ingestors discovered.")

    return registry

# -------------------------
# File state manager (thread-safe)
# -------------------------
class FileStateManager:
    """
    Manages ingest_state.json per subject safely across threads.
    Stores mapping: file_path -> sha256
    """
    def __init__(self, subject_kb_dir: str):
        self.registry_path = os.path.join(subject_kb_dir, "ingest_state.json")
        self.lock = Lock()
        self.state = self._load()

    def _load(self) -> Dict[str, str]:
        if os.path.exists(self.registry_path):
            try:
                with open(self.registry_path, "r", encoding="utf-8") as fh:
                    return json.load(fh)
            except Exception:
                logger.warning(f"Failed to load ingest state at {self.registry_path}; starting empty.")
                return {}
        return {}

    def get(self, file_path: str) -> Optional[str]:
        with self.lock:
            return self.state.get(file_path)

    def set(self, file_path: str, sha: str) -> None:
        with self.lock:
            self.state[file_path] = sha

    def save(self) -> None:
        with self.lock:
            try:
                with open(self.registry_path, "w", encoding="utf-8") as fh:
                    json.dump(self.state, fh, indent=2)
            except Exception as e:
                logger.error(f"Failed saving ingest state: {e}")

# -------------------------
# EmbeddingsManager skeleton
# -------------------------
class EmbeddingsManager:
    """
    Centralized embedding / vector-store factory.
    Keep simple — ingestors still handle chunking/embedding calls,
    but this utility centralizes common creation logic for Chroma.
    """
    def __init__(self, subject_kb_dir: str):
        self.subject_kb_dir = subject_kb_dir

    def chroma_store(self, subdir: str = "chroma_db", embedding_function=None):
        path = os.path.join(self.subject_kb_dir, subdir)
        os.makedirs(path, exist_ok=True)
        # If embedding_function is None, ingestors can call get_azure_embeddings() directly
        from langchain_chroma import Chroma
        return Chroma(persist_directory=path, embedding_function=embedding_function)

# -------------------------
# IngestCore orchestrator (class)
# -------------------------
class IngestCore:
    def __init__(self, max_workers: int = MAX_WORKERS):
        self.max_workers = max_workers
        self.ingestor_registry = discover_ingestors()

    def get_subjects(self) -> List[str]:
        base_dir = os.path.join(settings.BASE_DIR, "input")
        if not os.path.exists(base_dir):
            logger.warning(f"Input directory missing: {base_dir}")
            return []
        return [d for d in os.listdir(base_dir) if os.path.isdir(os.path.join(base_dir, d))]

    def collect_files_for_subject(self, subject: str) -> Dict[IngestorBase, List[str]]:
        """
        Walk subject folder and map files to ingestor instances
        Returns: {ingestor_instance: [full_path, ...], ...}
        """
        base = os.path.join(settings.BASE_DIR, "input", subject)
        collected: Dict[IngestorBase, List[str]] = {}
        for root, _, files in os.walk(base):
            for f in files:
                ext = os.path.splitext(f)[1].lower().lstrip(".")
                ing = self.ingestor_registry.get(ext)
                if not ing:
                    continue
                full = os.path.join(root, f)
                collected.setdefault(ing, []).append(full)
        return collected

    def process_subject(self, subject: str):
        logger.info(f"🚀 Processing subject: {subject}")
        subject_input_dir = os.path.join(settings.BASE_DIR, "input", subject)
        subject_kb_dir = os.path.join(settings.BASE_DIR, "knowledge_base", subject)
        os.makedirs(subject_kb_dir, exist_ok=True)

        file_state = FileStateManager(subject_kb_dir)
        module_to_files = self.collect_files_for_subject(subject)

        if not module_to_files:
            logger.info(f"No supported files found for subject {subject}")
            return

        # Create a thread pool that runs file-level tasks in parallel
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            future_to_task: Dict = {}

            for ingestor, files in module_to_files.items():
                logger.info(f"🔍 Using ingestor: {ingestor.__class__.__name__} for {len(files)} files")
                for fpath in files:
                    try:
                        sha = compute_sha(fpath)
                    except Exception as e:
                        logger.error(f"Failed computing SHA for {fpath}: {e}")
                        continue

                    last = file_state.get(fpath)
                    if last == sha:
                        logger.info(f"Skipping unchanged file: {os.path.basename(fpath)}")
                        continue

                    # reserve SHA immediately — avoids races where two threads process the same file
                    file_state.set(fpath, sha)

                    # submit file-level ingestion
                    future = executor.submit(self._run_ingestor_for_file, ingestor, subject, fpath, subject_kb_dir, file_state)
                    future_to_task[future] = (fpath, ingestor)

            # collect results; ensure exceptions are logged and do not break others
            for future in as_completed(future_to_task):
                fpath, ingestor = future_to_task[future]
                try:
                    future.result()
                    logger.info(f"✔ Completed ingest for {os.path.basename(fpath)}")
                except Exception as e:
                    logger.error(f"❌ Ingest failed for {os.path.basename(fpath)}: {e}")
                    logger.debug(traceback.format_exc())

        # persist state once all files done
        file_state.save()
        logger.info(f"✔ Finished processing subject: {subject}")

    def _run_ingestor_for_file(self, ingestor: IngestorBase, subject: str, fpath: str, subject_kb_dir: str, file_state: FileStateManager):
        """
        Wrap a single-file ingestion call with error isolation.
        ingestor.ingest_file may update subject_kb_dir (create chroma etc).
        """
        basename = os.path.basename(fpath)
        try:
            logger.info(f"Starting: {basename} (ingestor={ingestor.__class__.__name__})")
            # ingestor is expected to handle its own batching, retries, etc.
            ingestor.ingest_file(subject, fpath, subject_kb_dir)
            # on success: state already reserved; keep it
        except Exception as e:
            # rollback reservation so it can be retried later
            logger.error(f"Ingest error for {basename}: {e}")
            logger.debug(traceback.format_exc())
            # remove the entry so next run will retry
            file_state.set(fpath, None)
        finally:
            # immediate persistent write would be expensive per file; we persist per-subject after pool end
            pass

    def run_all(self, parallel_subjects: bool = False):
        subjects = self.get_subjects()
        if not subjects:
            logger.warning("No subject areas found in /input.")
            return

        if parallel_subjects:
            # process subjects in parallel (bounded)
            with ThreadPoolExecutor(max_workers=min(len(subjects), self.max_workers)) as s_executor:
                futures = {s_executor.submit(self.process_subject, s): s for s in subjects}
                for fut in as_completed(futures):
                    sub = futures[fut]
                    try:
                        fut.result()
                    except Exception as e:
                        logger.error(f"Failed processing subject {sub}: {e}")
        else:
            for s in subjects:
                try:
                    self.process_subject(s)
                except Exception as e:
                    logger.error(f"Failed processing subject {s}: {e}")

# -------------------------
# Module entrypoint
# -------------------------
def main():
    core = IngestCore(max_workers=MAX_WORKERS)
    core.run_all(parallel_subjects=False)  # change to True to parallelize subjects too

if __name__ == "__main__":
    main()
