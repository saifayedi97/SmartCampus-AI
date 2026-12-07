from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "SmartCampus AI API"
    api_v1_prefix: str = "/api/v1"
    database_url: str = "postgresql+psycopg://smartcampus:smartcampus_dev@localhost:5432/smartcampus"
    secret_key: str = "change-me-in-production-please-use-32+chars"
    cors_origins: str = "http://localhost:5173"
    # Public address of the site, used in login links and e-mails (e.g. https://smartcampus.sayf.tn)
    public_url: str = "http://localhost:5173"
    access_token_expire_minutes: int = 60 * 12
    visitor_session_hours: int = 72

    # --- LLM (any OpenAI-compatible endpoint: Ollama, vLLM, LM Studio, TGI...) ---
    # Leave llm_base_url empty to run the agent with its deterministic fallback brain.
    llm_base_url: str = ""
    llm_api_key: str = "not-needed"
    llm_model: str = "qwen2.5:7b-instruct"
    llm_timeout_seconds: float = 60.0
    llm_temperature: float = 0.3
    # Let the LLM rephrase the agent's factual drafts in the candidate's language (NLU always uses it when enabled)
    llm_rewrite: bool = True
    # Ask the server for constrained JSON output (slow with Ollama's grammar sampling; not needed, see llm.chat_json)
    llm_json_mode: bool = False

    # --- Embeddings / RAG ---
    # "hash" = dependency-free multilingual char n-gram embeddings (default, offline)
    # "sentence-transformers" = requires `pip install -r requirements-ml.txt`
    embedding_backend: str = "hash"
    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    embedding_dim: int = 384
    rag_top_k: int = 4
    corpus_dir: str = str(BACKEND_DIR / "data" / "corpus")
    iit_twin_dir: str = str(REPO_DIR / "frontend" / "public" / "iit-twin")

    # --- Speech (Whisper) ---
    # "faster-whisper" (local, requirements-ml.txt) or "openai" (OpenAI-compatible /audio/transcriptions)
    stt_backend: str = "faster-whisper"
    whisper_model: str = "small"
    # "cpu" keeps the (4 GB) GPU for the LLM; "auto" or "cuda" to run Whisper on the GPU
    whisper_device: str = "cpu"
    stt_base_url: str = ""
    stt_api_key: str = ""

    # --- Email ---
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "SmartCampus AI <no-reply@smartcampus.tn>"
    smtp_use_tls: bool = True

    # --- Agentic follow-up rules ---
    followup_inactivity_days: int = 3
    followup_max_reminders: int = 2

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
