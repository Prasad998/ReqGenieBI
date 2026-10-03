import os
from dotenv import load_dotenv
from pydantic_settings import BaseSettings
from langchain_openai import AzureChatOpenAI, AzureOpenAIEmbeddings

# ----------------------------------------------------------------------
# Resolve BASE_DIR relative to this file's location
# ----------------------------------------------------------------------
_GLOBAL_BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ENV_PATH = os.path.abspath(os.path.join(_GLOBAL_BASE_DIR, "..", "..", ".env"))

if not os.path.exists(ENV_PATH):
    raise FileNotFoundError(f".env file not found at {ENV_PATH}")

load_dotenv(dotenv_path=ENV_PATH)


class Settings(BaseSettings):

    # ------------------------------------------------------------------
    # Base Directory (must live INSIDE the class so settings.BASE_DIR works)
    # ------------------------------------------------------------------
    BASE_DIR: str = _GLOBAL_BASE_DIR

    # ------------------------------------------------------------------
    # Azure OpenAI Settings (loaded automatically from .env)
    # ------------------------------------------------------------------
    AZURE_OPENAI_API_KEY: str
    AZURE_OPENAI_ENDPOINT: str
    AZURE_OPENAI_API_VERSION: str
    AZURE_OPENAI_DEPLOYMENT_NAME: str
    AZURE_OPENAI_EMBEDDING_DEPLOYMENT_NAME: str = "text-embedding-3-large"

    # ------------------------------------------------------------------
    # INPUT directories (raw files)
    # ------------------------------------------------------------------
    INPUT_DIR: str = os.path.join(BASE_DIR, "input")
    BRD_DIR: str = os.path.join(INPUT_DIR, "BRD")
    KPI_DIR: str = os.path.join(INPUT_DIR, "KPI")
    WIREFRAME_DIR: str = os.path.join(INPUT_DIR, "Wireframe")
    DATA_DIR: str = os.path.join(INPUT_DIR, "Data")

    # ------------------------------------------------------------------
    # OUTPUT directories (permanent storage)
    # ------------------------------------------------------------------
    KNOWLEDGE_BASE_DIR: str = os.path.join(BASE_DIR, "knowledge_base")
    CHROMA_DB_PATH: str = os.path.join(KNOWLEDGE_BASE_DIR, "chroma_db")
    JSON_OUTPUT_DIR: str = os.path.join(KNOWLEDGE_BASE_DIR, "json_outputs")

    class Config:
        env_file = ENV_PATH
        env_file_encoding = "utf-8"
        extra = "ignore"


settings = Settings()


# ======================================================================
#   Azure OpenAI Service Factory Methods (Previously azure_openai_service.py)
# ======================================================================

def get_azure_embeddings():
    """Return AzureOpenAIEmbeddings instance using config variables."""
    return AzureOpenAIEmbeddings(
        azure_deployment=settings.AZURE_OPENAI_EMBEDDING_DEPLOYMENT_NAME,
        openai_api_key=settings.AZURE_OPENAI_API_KEY,
        azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
        model="text-embedding-3-large",
    )


def get_azure_llm(temperature: float = 0.0):
    """Return AzureChatOpenAI LLM instance with configured deployment."""
    return AzureChatOpenAI(
        azure_deployment=settings.AZURE_OPENAI_DEPLOYMENT_NAME,
        openai_api_key=settings.AZURE_OPENAI_API_KEY,
        azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
        api_version=settings.AZURE_OPENAI_API_VERSION,
        temperature=temperature,
    )
