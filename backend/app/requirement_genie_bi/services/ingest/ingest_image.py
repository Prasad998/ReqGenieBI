import os, time, json, base64
from langchain_chroma import Chroma
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_openai import AzureChatOpenAI
from langchain_core.messages import HumanMessage

from app.requirement_genie_bi.config.config import get_azure_embeddings
from app.requirement_genie_bi.config.config import settings
from app.requirement_genie_bi.utils.logger import setup_logger

logger = setup_logger("ingest_image")

# -------------------------------------------------------------------------
# Required for ingest_core dynamic discovery
# -------------------------------------------------------------------------
SUPPORTED_EXTENSIONS = [".png", ".jpg", ".jpeg"]

# -------------------------------------------------------------------------
# Helper: Convert image to base64
# -------------------------------------------------------------------------
def image_to_base64(image_path: str) -> str:
    with open(image_path, "rb") as img_file:
        return base64.b64encode(img_file.read()).decode("utf-8")

# -------------------------------------------------------------------------
# Helper: Analyze image using Azure GPT-4o
# -------------------------------------------------------------------------
def analyze_image_with_gpt4o(image_b64: str, prompt: str) -> str:
    chat = AzureChatOpenAI(
        api_key=settings.AZURE_OPENAI_API_KEY,
        azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
        deployment_name=settings.AZURE_OPENAI_DEPLOYMENT_NAME,
        api_version=settings.AZURE_OPENAI_API_VERSION,
        temperature=0.0,
        max_tokens=4000,
    )

    message = HumanMessage(
        content=[
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"}}]
    )

    response = chat.invoke([message])
    return response.content

# -------------------------------------------------------------------------
# Helper: Flatten JSON into text
# -------------------------------------------------------------------------
def json_to_text(data: dict) -> str:
    lines = []

    def _flatten(obj, parent=""):
        if isinstance(obj, dict):
            for k, v in obj.items():
                _flatten(v, f"{parent}{k}: ")
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                _flatten(v, f"{parent}[{i}] ")
        else:
            lines.append(f"{parent}{obj}")

    _flatten(data)
    return "\n".join(lines)

# -------------------------------------------------------------------------
# Load, analyze, and chunk image files
# -------------------------------------------------------------------------
def load_image_chunks(subject, file_list, subject_kb_dir):
    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    all_docs = []

    json_output_dir = os.path.join(subject_kb_dir, "json_outputs")
    os.makedirs(json_output_dir, exist_ok=True)

    for path in file_list:
        file_name = os.path.basename(path)

        try:
            logger.info(f"Analyzing image via GPT-4o: {file_name}")

            img_b64 = image_to_base64(path)

            prompt = (
                "Analyze this image and describe its visual elements. "
                "If it contains charts, KPIs, wireframes, labels, data points, or tables, "
                "return structured JSON describing them clearly."
            )

            response_text = analyze_image_with_gpt4o(img_b64, prompt)

            try:
                result_json = json.loads(response_text)
            except json.JSONDecodeError:
                result_json = {"content": response_text}

            json_path = os.path.join(json_output_dir, f"{os.path.splitext(file_name)[0]}.json")
            with open(json_path, "w", encoding="utf-8") as out_f:
                json.dump(result_json, out_f, indent=4, ensure_ascii=False)

            text = json_to_text(result_json)
            chunks = splitter.split_text(text)

            all_docs.append((file_name, chunks))
            logger.info(f"{file_name} → {len(chunks)} chunks")

        except Exception as e:
            logger.error(f"Failed processing {file_name}: {e}")

    return all_docs

# -------------------------------------------------------------------------
# Store embeddings
# -------------------------------------------------------------------------
def create_and_store_embeddings(all_docs, subject, subject_kb_dir):
    if not all_docs:
        logger.info(f"No image files to embed for subject '{subject}'.")
        return

    embeddings = get_azure_embeddings()
    chroma_path = os.path.join(subject_kb_dir, "chroma_db")
    os.makedirs(chroma_path, exist_ok=True)

    vector_store = Chroma(
        persist_directory=chroma_path,
        embedding_function=embeddings
    )

    existing_docs = set()
    try:
        metadata = vector_store.get(include=["metadatas"]).get("metadatas", [])
        for meta in metadata:
            if meta and "source" in meta:
                existing_docs.add(meta["source"])
    except Exception:
        pass

    for file_name, chunks in all_docs:
        source_key = f"{subject}/{file_name}"

        if source_key in existing_docs:
            logger.info(f"Skipping {file_name} — already in DB.")
            continue

        metadatas = [{"source": source_key} for _ in chunks]

        for i in range(0, len(chunks), 100):
            batch = chunks[i:i + 100]
            batch_meta = metadatas[i:i + 100]
            vector_store.add_texts(batch, metadatas=batch_meta)
            time.sleep(1)

        logger.info(f"{file_name} embeddings stored successfully.")

# -------------------------------------------------------------------------
# Main (called by ingest_core)
# -------------------------------------------------------------------------
def main(subject, file_list, subject_kb_dir):
    try:
        docs = load_image_chunks(subject, file_list, subject_kb_dir)
        create_and_store_embeddings(docs, subject, subject_kb_dir)
    except Exception as e:
        logger.error(f"Image ingestion failed for subject '{subject}': {e}")


if __name__ == "__main__":
    print("Run via ingest_core, not directly.")
