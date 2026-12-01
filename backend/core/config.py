"""
Application configuration management.
Uses pydantic-settings for environment variable handling.

"""

from functools import lru_cache
from typing import Optional, Dict

from pydantic_settings import BaseSettings
from pydantic import Field
from cryptography.fernet import Fernet


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Application
    APP_NAME: str = "Agentium"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = Field(default=False, env="DEBUG")
    
    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    WORKERS: int = 1
    
    # Database
    DATABASE_URL: str = Field(
        default="postgresql://agentium:agentium@postgres:5432/agentium",
        env="DATABASE_URL"
    )
    DATABASE_POOL_SIZE: int = 20
    DATABASE_MAX_OVERFLOW: int = 10
    DATABASE_POOL_TIMEOUT: int = 30       # seconds to wait for a free connection
    DATABASE_POOL_RECYCLE: int = 1800     # seconds before a connection is recycled
    
    # Redis (Message Bus)
    REDIS_URL: str = Field(
        default="redis://redis:6379/0",
        env="REDIS_URL"
    )
    REDIS_POOL_SIZE: int = 50
    REDIS_TIMEOUT: int = 5  # seconds

    # Tool execution — default per-call timeout for agent tool calls (seconds)
    TOOL_TIMEOUT_DEFAULT: float = Field(default=60.0, env="TOOL_TIMEOUT_DEFAULT")

    # Loop & Runaway Detection (Phase 20.4)
    LOOP_DETECTION_MAX_IDENTICAL_CALLS: int = Field(default=3, env="LOOP_DETECTION_MAX_IDENTICAL_CALLS")
    LOOP_DETECTION_MAX_CALL_HISTORY: int = Field(default=50, env="LOOP_DETECTION_MAX_CALL_HISTORY")
    LOOP_DETECTION_BUDGET_USD: Optional[float] = Field(default=None, env="LOOP_DETECTION_BUDGET_USD")
    LOOP_DETECTION_BUDGET_TOKENS: Optional[int] = Field(default=None, env="LOOP_DETECTION_BUDGET_TOKENS")
    LOOP_DETECTION_TRACK_PER_TOOL: bool = Field(default=True, env="LOOP_DETECTION_TRACK_PER_TOOL")

    # Vector Database (ChromaDB)
    CHROMA_PERSIST_DIR: str = "./chroma_data"
    CHROMA_HOST: Optional[str] = None  # For server mode, default None = embedded
    CHROMA_PORT: int = 8000
    EMBEDDING_MODEL: str = "BAAI/bge-base-en-v1.5"
    EMBEDDING_DIM: int = 768
    EMBEDDING_ACTIVE_VERSION: str = "v2"          # global default (v1/MiniLM retired)
    EMBEDDING_ACTIVE_VERSIONS: dict = {}          # per-collection overrides (all v2)
    EMBEDDING_MIN_RELEVANCE: float = 0.0  # RAG min-relevance filter; 0.0 = off

    # Speaker Identification (Phase 10.3 / 15.4)
    SPEAKER_ID_ENABLED: bool = Field(default=True, env="SPEAKER_ID_ENABLED")
    SPEAKER_ID_MODEL_SOURCE: str = Field(
        default="speechbrain/spkrec-ecapa-voxceleb", env="SPEAKER_ID_MODEL_SOURCE"
    )
    SPEAKER_ID_THRESHOLD: float = Field(default=0.70, env="SPEAKER_ID_THRESHOLD")
    SPEAKER_ID_MIN_DURATION_S: float = Field(default=1.0, env="SPEAKER_ID_MIN_DURATION_S")
    SPEAKER_ID_CACHE_DIR: str = Field(
        default="./models/speechbrain", env="SPEAKER_ID_CACHE_DIR"
    )
    SPEAKER_ID_REQUIRE_LIVENESS: bool = Field(
        default=False, env="SPEAKER_ID_REQUIRE_LIVENESS"
    )

    # Message Bus (Phase 1)
    MESSAGE_BUS_ENABLED: bool = True
    MESSAGE_STREAM_MAXLEN: int = 1000  # Max messages per agent inbox
    MESSAGE_TTL_SECONDS: int = 86400  # 24 hours
    
    # Rate Limiting (per tier: msg/sec)
    RATE_LIMIT_HEAD: int = 100     # 0xxxx
    RATE_LIMIT_COUNCIL: int = 20   # 1xxxx
    RATE_LIMIT_LEAD: int = 10      # 2xxxx
    RATE_LIMIT_TASK: int = 5       # 3xxxx
    
    # Security
    SECRET_KEY: str = Field(default="7fcf37764e0d9ab783ceb7a76b71d76fda122aabeaa20062d86e2bb0dfd2d3dd", env="SECRET_KEY")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    ENCRYPTION_KEY: str = Field(
        default_factory=lambda: Fernet.generate_key().decode(),
        env="ENCRYPTION_KEY"
    )
    
    # CORS
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://localhost:5173"

    # ------------------------------------------------------------------
    # Local service fallbacks (kept in config so the rest of the
    # codebase never hard-codes a localhost URL)
    # ------------------------------------------------------------------
    OLLAMA_BASE_URL: str = Field(default="http://localhost:11434/v1", env="OLLAMA_BASE_URL")
    WHATSAPP_BRIDGE_URL: str = Field(default="ws://localhost:3000", env="WHATSAPP_BRIDGE_URL")
    BB_BASE_URL: str = Field(default="http://localhost:1234", env="BB_BASE_URL")
    BASE_API_URL: str = Field(default="http://localhost:8000", env="BASE_API_URL")

    # Monitoring
    HEALTH_CHECK_INTERVAL: int = 300  # seconds
    
    # Phase 9: Alerting (SMTP — skipped if not configured)
    SMTP_HOST: Optional[str] = Field(default=None, env="SMTP_HOST")
    SMTP_PORT: int = Field(default=587, env="SMTP_PORT")
    SMTP_USER: Optional[str] = Field(default=None, env="SMTP_USER")
    SMTP_PASSWORD: Optional[str] = Field(default=None, env="SMTP_PASSWORD")
    ALERT_EMAIL_TO: Optional[str] = Field(default=None, env="ALERT_EMAIL_TO")
    WEBHOOK_ALERT_URL: Optional[str] = Field(default=None, env="WEBHOOK_ALERT_URL")

    # Phase 14.7.3: Alert Deduplication
    ALERT_DEDUP_WINDOW_SECONDS: int = Field(default=300, env="ALERT_DEDUP_WINDOW_SECONDS")  # Default 5 minutes
    ALERT_DEDUP_WINDOWS: Dict[str, int] = Field(default_factory=lambda: {
        "constitutional_patrol_suspension": 600,    # 10 min for constitutional suspensions
        "stale_task_detected": 3600,                 # 1 hour for stale tasks
        "council_member_inactive": 1800,             # 30 min for council issues
        "critic_queue_stuck": 600,                   # 10 min for critic queue
        "termination_recommended": 1800,             # 30 min for termination recommendations
        "anomaly_detected": 300,                     # 5 min for anomalies (default)
    }, env="ALERT_DEDUP_WINDOWS")
    
    # Phase 9: Memory Management — retention / archival periods
    AUDIT_LOG_RETENTION_DAYS: int = Field(default=90, env="AUDIT_LOG_RETENTION_DAYS")
    AUDIT_LOG_ARCHIVE_ENABLED: bool = Field(default=True, env="AUDIT_LOG_ARCHIVE_ENABLED")
    AUDIT_LOG_ARCHIVE_RETENTION_DAYS: int = Field(default=365, env="AUDIT_LOG_ARCHIVE_RETENTION_DAYS")
    TASK_ARCHIVE_DAYS: int = Field(default=30, env="TASK_ARCHIVE_DAYS")
    CONSTITUTION_MAX_VERSIONS: int = Field(default=10, env="CONSTITUTION_MAX_VERSIONS")
    
    # Phase 9: Database Maintenance — batch cleanup settings
    DB_MAINTENANCE_BATCH_SIZE: int = Field(default=1000, env="DB_MAINTENANCE_BATCH_SIZE")
    DB_MAINTENANCE_BATCH_SLEEP: float = Field(default=0.1, env="DB_MAINTENANCE_BATCH_SLEEP")
    
    # Phase 9: Security Hardening
    TOKEN_EXPIRY_DAYS: int = Field(default=7, env="TOKEN_EXPIRY_DAYS")
    MAX_CONCURRENT_SESSIONS: int = Field(default=5, env="MAX_CONCURRENT_SESSIONS")
    API_RATE_LIMIT_PER_MINUTE: int = Field(default=100, env="API_RATE_LIMIT_PER_MINUTE")
    
    # Remote Executor (Phase 6.6)
    REMOTE_EXECUTOR_ENABLED: bool = Field(default=True, env="REMOTE_EXECUTOR_ENABLED")
    SANDBOX_TIMEOUT_SECONDS: int = Field(default=300, env="SANDBOX_TIMEOUT_SECONDS")
    SANDBOX_MEMORY_MB: int = Field(default=512, env="SANDBOX_MEMORY_MB")
    SANDBOX_CPU_LIMIT: float = Field(default=1.0, env="SANDBOX_CPU_LIMIT")
    MAX_CONCURRENT_SANDBOXES: int = Field(default=10, env="MAX_CONCURRENT_SANDBOXES")
    SANDBOX_NETWORK_ENABLED: bool = Field(default=False, env="SANDBOX_NETWORK_ENABLED")
    
    # Phase 10.1: Browser Control
    BROWSER_ENABLED: bool = Field(default=True, env="BROWSER_ENABLED")
    BROWSER_TIMEOUT_SECONDS: int = Field(default=30, env="BROWSER_TIMEOUT_SECONDS")
    BROWSER_MAX_CONCURRENT: int = Field(default=5, env="BROWSER_MAX_CONCURRENT")
    BROWSER_BLOCKED_DOMAINS: str = Field(default="", env="BROWSER_BLOCKED_DOMAINS")
    
    # Phase 10.3: Voice Channels
    TWILIO_ACCOUNT_SID: Optional[str] = Field(default=None, env="TWILIO_ACCOUNT_SID")
    TWILIO_AUTH_TOKEN: Optional[str] = Field(default=None, env="TWILIO_AUTH_TOKEN")
    DISCORD_VOICE_ENABLED: bool = Field(default=False, env="DISCORD_VOICE_ENABLED")
    
    # Phase 10.4: Autonomous Learning
    LEARNING_DECAY_DAYS: int = Field(default=30, env="LEARNING_DECAY_DAYS")
    LEARNING_DECAY_RATE: float = Field(default=0.85, env="LEARNING_DECAY_RATE")
    LEARNING_MIN_CONFIDENCE: float = Field(default=0.1, env="LEARNING_MIN_CONFIDENCE")
    
    # Phase 11.2: Federation
    FEDERATION_ENABLED: bool = Field(default=False, env="FEDERATION_ENABLED")
    FEDERATION_INSTANCE_NAME: str = Field(default="Agentium-Primary", env="FEDERATION_INSTANCE_NAME")
    FEDERATION_INSTANCE_URL: str = Field(default="http://localhost:8000", env="FEDERATION_INSTANCE_URL")
    FEDERATION_SHARED_SECRET: str = Field(default="change_me_in_production", env="FEDERATION_SHARED_SECRET")
    FEDERATION_HEARTBEAT_INTERVAL: int = Field(default=300, env="FEDERATION_HEARTBEAT_INTERVAL")  # seconds
    FEDERATION_STALE_TIMEOUT_MINUTES: int = Field(default=1440, env="FEDERATION_STALE_TIMEOUT_MINUTES")  # 24h
    
    # Phase 11.4: Mobile Push Notifications
    FCM_SERVER_KEY: Optional[str] = Field(default=None, env="FCM_SERVER_KEY")
    APNS_KEY_ID: Optional[str] = Field(default=None, env="APNS_KEY_ID")
    APNS_TEAM_ID: Optional[str] = Field(default=None, env="APNS_TEAM_ID")
    APNS_KEY_PATH: Optional[str] = Field(default=None, env="APNS_KEY_PATH")
    APNS_BUNDLE_ID: str = Field(default="com.agentium.app", env="APNS_BUNDLE_ID")
    PUSH_NOTIFICATION_ENABLED: bool = Field(default=False, env="PUSH_NOTIFICATION_ENABLED")

    # Phase 19.3: PII Scrubbing & Session Isolation
    PII_SCRUBBING_ENABLED: bool = Field(default=True, env="PII_SCRUBBING_ENABLED")
    PII_REDACTION_MODE: str = Field(default="FULL_REDACT", env="PII_REDACTION_MODE")  # MASK, FULL_REDACT, HASH, TOKENIZE, REMOVE
    PII_ENABLED_DETECTORS: str = Field(
        default="EMAIL,PHONE,SSN,API_KEY,PASSWORD,CREDIT_CARD,ADDRESS",
        env="PII_ENABLED_DETECTORS",
        description="Comma-separated list of PII types to detect (NAME disabled by default due to false positives)"
    )
    PII_CUSTOM_PATTERNS: str = Field(
        default="",
        env="PII_CUSTOM_PATTERNS",
        description="JSON dict of custom regex patterns: {'type_name': 'regex_pattern'}"
    )
    PII_SESSION_ISOLATION_ENABLED: bool = Field(default=True, env="PII_SESSION_ISOLATION_ENABLED")

    # ── Workflow Engine (006_workflow) ────────────────────────────────────────
    CELERY_BROKER_URL: str = Field(
        default="redis://redis:6379/0",
        env="CELERY_BROKER_URL",
    )
    CELERY_RESULT_BACKEND: str = Field(
        default="redis://redis:6379/0",
        env="CELERY_RESULT_BACKEND",
    )

    # Stock price tool
    STOCK_API_KEY: str = Field(default="", env="STOCK_API_KEY")
    STOCK_API_PROVIDER: str = Field(
        default="yfinance",
        env="STOCK_API_PROVIDER",
    )

    # Default broker email
    DEFAULT_BROKER_EMAIL: str = Field(default="", env="DEFAULT_BROKER_EMAIL")

    # ── File Processing ───────────────────────────────────────────────────────
    # Controls how much text is extracted from uploaded files and injected
    # into the AI prompt context. Tune these to balance AI comprehension
    # against token cost and context window size.

    FILE_EXTRACTION_MAX_CHARS: int = Field(
        default=40_000,
        env="FILE_EXTRACTION_MAX_CHARS",
        description=(
            "Maximum characters extracted per file for AI context injection. "
            "~40K chars ≈ ~10K tokens. Reduce to save tokens; increase for "
            "better comprehension of large documents."
        ),
    )

    PDF_EXTRACTION_ENABLED: bool = Field(
        default=True,
        env="PDF_EXTRACTION_ENABLED",
        description=(
            "Enable pypdf text extraction at upload time. "
            "Set to false to disable PDF parsing (e.g. if pypdf causes issues "
            "with a particular PDF format or is too slow for large files)."
        ),
    )

    VISION_ENABLED: bool = Field(
        default=True,
        env="VISION_ENABLED",
        description=(
            "Enable image metadata extraction and vision-model descriptions. "
            "When True, image uploads include dimension/format metadata in the "
            "AI context. Future: enables full vision API calls for capable models."
        ),
    )

    RESPONSE_DELIVERY_ENVELOPE: bool = Field(
        default=True,
        env="RESPONSE_DELIVERY_ENVELOPE",
        description=(
            "Emit structured response envelope (ack/summary/detail/complete) "
            "instead of raw content events. Set to false for legacy behavior."
        ),
    )

    @property
    def cors_origins(self) -> list:
        """Parse CORS origins string to list."""
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",")]
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True
        extra = "allow"


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


settings = get_settings()