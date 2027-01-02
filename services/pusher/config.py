import sys

from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict


# How long one model call may take, and how often it is tried again (owner,
# 2027-01-02, docs/plans/promoter-limits.md): the SDK's own are 600 s and two
# retries. Reading a programme or a photo has the longer one: a poster with 25
# nights took 34 s.
TIMEOUT_S = 20.0
READ_TIMEOUT_S = 60.0
MAX_RETRIES = 1
# The longest answer paid for, in tokens. 25 events are about 3,400, a reply 60.
READ_TOKENS = 8_000
REPLY_TOKENS = 300


class Settings(BaseSettings):
    neo4j_uri: str = Field(..., alias="NEO4J_URI")
    neo4j_user: str = Field("neo4j", alias="NEO4J_USERNAME")
    neo4j_password: str = Field(..., alias="NEO4J_PASSWORD")
    neo4j_database: str = Field("neo4j", alias="NEO4J_DATABASE")
    neo4j_max_pool_size: int = Field(5, alias="PUSHER_NEO4J_MAX_POOL_SIZE")

    model_config = SettingsConfigDict(
        env_file="../../.env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    openai_api_key: str = Field(..., alias="OPENAI_API_KEY")
    # GPT-6 Luna (owner, 2026-11-08, docs/plans/done/model-bench.md step 10). No dated
    # snapshot yet; pin one when it does: refine_draft returns the draft
    # unchanged when a reply will not parse, so a silent model swap costs
    # extractions with nothing in the logs. Rollback: `make models-rollback`.
    conversation_model: str = Field("gpt-6-luna", alias="OPENAI_MODEL")
    # Same env key the retriever's classifier uses, so OpenAI names only in the
    # root .env. Here it only detects the reply language.
    classifier_model: str = Field("gpt-6-luna", alias="CLASSIFIER_MODEL")
    # reasoning_effort for both: "none" lets Luna take the temperatures the
    # calls set; empty sends none (gpt-4o, gpt-4o-mini).
    reasoning: str = Field("none", alias="PUSHER_REASONING")
    embedding_model: str = Field("text-embedding-3-small", alias="EMBEDDINGS_MODEL")
    whisper_model: str = Field("whisper-1", alias="WHISPER_MODEL")

    # Nominatim geocode cache (D12) — path relative to the service CWD.
    geocode_cache_path: str = Field(".geocode_cache.json", alias="GEOCODE_CACHE_PATH")
    # Set it and the geocode cache and its 1 req/s gate become shared across
    # replicas; unset keeps the process-local JSON file (see geocode_store.py).
    redis_url: str = Field("", alias="REDIS_URL")
    # Shared with the gateway; empty disables the check (see internal_auth.py).
    internal_api_key: str = Field("", alias="INTERNAL_API_KEY")

    # push_records: the write verdict, joined to the gateway's conversation_logs
    # on request_id. Empty URL disables the write — local runs and tests. This
    # makes the pusher the fourth holder of the full-RLS-bypass service key; the
    # standing mitigation is a scoped insert-only Postgres role for all four,
    # which is tracked and not done.
    supabase_url: str = Field("", alias="SUPABASE_URL")
    supabase_service_role_key: str = Field("", alias="SUPABASE_SERVICE_ROLE_KEY")

    # Tracing into Arize Phoenix (laiive_shared.tracing). The instrumentor patches
    # the openai module, so the three module-level OpenAI clients are covered
    # without being touched.
    phoenix_enabled: bool = Field(False, alias="PHOENIX_ENABLED")
    phoenix_collector_endpoint: str = Field(
        "http://localhost:6006", alias="PHOENIX_COLLECTOR_ENDPOINT"
    )
    phoenix_api_key: str = Field("", alias="PHOENIX_API_KEY")


try:
    settings = Settings()
except ValidationError as e:
    missing = sorted(
        {str(err["loc"][0]) for err in e.errors() if err["type"] == "missing"}
    )
    sys.exit(
        "pusher config: missing required environment keys: "
        + ", ".join(missing)
        + "\n(.env is loaded from ../../.env relative to CWD — run from services/pusher)"
    )
