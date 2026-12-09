from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    OLLAMA_BASE_URL: str = "http://localhost:11434"
    LLM_PROVIDER: str = "ollama"
    RAG_QUERY_TIMEOUT_SECONDS: float = Field(default=120.0, gt=0, allow_inf_nan=False)
    LLM_TIMEOUT_SECONDS: float = Field(default=120.0, gt=0)
    LLM_MODEL: str = "qwen2.5:7b"
    CONTEXTUALIZATION_ENABLED: bool = True
    CONTEXTUALIZATION_ALLOW_EXTERNAL_HISTORY: bool = False
    CONTEXTUALIZATION_PROVIDER: str = ""
    CONTEXTUALIZATION_MODEL: str = ""
    GOOGLE_API_KEY: SecretStr = SecretStr("")
    OPENROUTER_API_KEY: SecretStr = SecretStr("")
    LLM_THINKING: Literal["default", "off", "on"] = "default"
    EMBED_MODEL: str = "bge-m3"
    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_COLLECTION: str = "normativa"
    QDRANT_EXPERIMENT_COLLECTION: str = "normativa_exp_contextual"
    EMBED_CONTEXT_MAX_BYTES: int = Field(default=600, ge=128, le=1200)
    RAG_GENERATION_CONTRACT: Literal["legacy", "compact", "corrected", "natural_cited"] = "legacy"
    RAG_VERIFICATION_ENABLED: bool = False
    RAG_VERIFICATION_TIMEOUT_SECONDS: float = Field(default=120.0, gt=0)
    RAG_VERIFICATION_OUTPUT_TOKENS: int = Field(default=1400, ge=1)
    RAG_EMBEDDING_STRATEGY: Literal["original", "contextual"] = "original"
    SQLITE_PATH: str = "data/db/normativa.db"
    DATA_DIR: str = "data"
    APP_ENV: Literal["development", "production"] = "development"
    PUBLIC_ORIGIN: str = ""
    ADMIN_API_KEY: str = Field(default="", repr=False)
    ADMIN_SESSION_SECONDS: int = Field(default=3600, ge=60, le=86400)
    MAX_PDF_BYTES: int = Field(default=25 * 1024 * 1024, ge=1024)
    MAX_CONCURRENT_QUERIES: int = Field(default=2, ge=1, le=8)

    # Umbral de confianza OCR (heurístico, no garantía de exactitud textual)
    OCR_CONFIDENCE_THRESHOLD: float = 75.0

    # Parámetros de recuperación RAG
    RAG_TOP_K: int = Field(default=5, ge=1)
    RAG_MAX_CONTEXT_CHUNKS: int = Field(default=14, ge=1)
    RAG_CONTEXT_TOKENS: int = Field(default=10240, ge=4096, le=32768)
    RAG_OUTPUT_TOKENS: int = Field(default=1400, ge=1)
    RAG_TEMPLATE_RESERVE_TOKENS: int = Field(default=256, ge=64)
    RAG_TOKEN_ESTIMATION: Literal["bytes", "qwen2"] = "qwen2"
    RAG_EXPANSION_UNITS: int = Field(default=2, ge=0)
    RAG_MAX_EXPANDED_CHUNKS: int | None = Field(default=12, ge=0)
    RAG_MIN_SCORE: float = 0.0  # 0.0 = sin filtro de umbral; ajustar en producción

    @property
    def rag_collection(self) -> str:
        if self.RAG_EMBEDDING_STRATEGY == "contextual":
            if self.QDRANT_EXPERIMENT_COLLECTION == self.QDRANT_COLLECTION:
                raise ValueError("La colección de consulta contextual debe ser independiente.")
            return self.QDRANT_EXPERIMENT_COLLECTION
        return self.QDRANT_COLLECTION

    @property
    def conversational_profile_allowed(self) -> bool:
        """Solo el perfil evaluado puede usar historial en consultas de producción."""
        provider = (self.CONTEXTUALIZATION_PROVIDER or self.LLM_PROVIDER).strip().lower()
        model = (self.CONTEXTUALIZATION_MODEL or self.LLM_MODEL).strip()
        return (
            self.CONTEXTUALIZATION_ENABLED
            and self.CONTEXTUALIZATION_ALLOW_EXTERNAL_HISTORY
            and (provider, model) == ("gemini", "gemini-3.1-flash-lite")
        )


settings = Settings()
