import sys

from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    neo4j_uri: str = Field(..., alias="NEO4J_URI")
    neo4j_user: str = Field("neo4j", alias="NEO4J_USERNAME")
    neo4j_password: str = Field(..., alias="NEO4J_PASSWORD")
    neo4j_database: str = Field("neo4j", alias="NEO4J_DATABASE")
    neo4j_max_pool_size: int = Field(5, alias="SEARCH_NEO4J_MAX_POOL_SIZE")

    model_config = SettingsConfigDict(
        env_file="../../.env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    openai_api_key: str = Field(..., alias="OPENAI_API_KEY")
    tavily_api_key: str = Field(..., alias="TAVILY_API_KEY")

    # The discovery pipeline's providers (docs/plans/city-discovery-pipeline.md).
    # Optional: the service boots without them, and a stage whose provider has
    # no key refuses to run instead of failing mid-way. The service runs in
    # compose, where env_file is the only source; a hand-run script must load
    # the root .env with override=True, because an empty variable in the shell
    # outranks the file (2026-11-10).
    serpapi_api_key: str = Field("", alias="SERPAPI_API_KEY")
    apify_token: str = Field("", alias="APIFY_TOKEN")
    anthropic_api_key: str = Field("", alias="ANTHROPIC_API_KEY")
    # Flyers are read by Claude Sonnet 5.5 (owner, 2026-11-10): printed-only,
    # per-field confidence, JSON schema output (laiive_shared.flyer).
    flyer_model: str = Field("claude-sonnet-5-5", alias="SEARCH_FLYER_MODEL")
    # "always" reads every flyer a collector sees, so the dataset grows with
    # every post; "needed" only when the caption lacks a date, a venue or an act.
    # `needed` (owner, 2026-11-10, after the registry came out at 152 Instagram
    # sources): the poster is read when the caption lacks a date or a venue, or
    # names no act. `always` reads every poster, for the dataset.
    flyer_read: str = Field("needed", alias="SEARCH_FLYER_READ")
    # A trusted source's new, complete item is written without review from this
    # confidence up (owner, GATE 2). Every source starts untrusted.
    trusted_confidence: float = Field(0.9, alias="SEARCH_TRUSTED_CONFIDENCE")
    # Per provider, per run and per month; a JSON object here overrides any of
    # the defaults in agent.pipeline.runs.BUDGETS, e.g. {"serpapi": {"run": 20}}.
    budgets: dict[str, dict[str, float]] = Field({}, alias="SEARCH_BUDGETS")
    # The flyer dataset's local folder (a compose volume in production).
    data_dir: str = Field("data", alias="SEARCH_DATA_DIR")

    # Reports outlive a restart: they persist in Supabase (service-role only).
    supabase_url: str = Field(..., alias="SUPABASE_URL")
    supabase_service_role_key: str = Field(..., alias="SUPABASE_SERVICE_ROLE_KEY")

    # Extraction runs on the cheap model first; the fallback re-reads a page
    # only when mini finds nothing on a page that plainly lists events (05: batch cost).
    # Dated snapshots, not the floating alias — see the note in the retriever's
    # config. _extract returns None on an unparseable reply and the sweep just
    # records zero events for the page, so drift reads as "quiet week".
    extraction_model: str = Field(
        "gpt-4o-mini-2024-07-18", alias="SEARCH_EXTRACTION_MODEL"
    )
    extraction_fallback_model: str = Field(
        "gpt-4o-2024-08-06", alias="SEARCH_EXTRACTION_FALLBACK_MODEL"
    )
    embedding_model: str = Field("text-embedding-3-small", alias="EMBEDDINGS_MODEL")

    # Sweep bounds — a sweep is a synchronous admin call, keep it minutes not hours.
    #
    # These two bound different budgets and are easy to confuse. A Tavily call
    # costs one credit whatever it returns, so results_per_query is free; only
    # max_pages, applied after the calls, bounds the OpenAI extraction bill.
    #
    # results_per_query is free, so it sits at Tavily's practical ceiling.
    # max_pages is the one that costs: a searched page is one gpt-4o-mini
    # extraction, a vouched one up to page_reader.AGENDA_MAX_CHUNKS of them.
    # It has to scale with the number of query templates or the extra queries
    # are paid for and then truncated away unread — five templates reaching
    # five kinds of site is pointless if only the first one's results survive.
    sweep_max_pages: int = Field(25, alias="SEARCH_SWEEP_MAX_PAGES")
    sweep_results_per_query: int = Field(10, alias="SEARCH_RESULTS_PER_QUERY")
    # Write a sweep's "new" candidates straight to the graph when it finishes
    # (owner's call, 2026-10-08), instead of waiting for a human approve. The
    # dedup marks and the writer's own probe stand between a sweep and a
    # duplicate. False puts sweeps back to dry-run: a Fly secret, no deploy.
    sweep_auto_write: bool = Field(True, alias="SEARCH_SWEEP_AUTO_WRITE")

    # Cosine score above which a vector neighbour is flagged as a likely
    # duplicate in the dry-run report (advisory — the writer's own probe is
    # what actually refuses a duplicate on approve).
    dedup_similarity: float = Field(0.92, alias="SEARCH_DEDUP_SIMILARITY")

    geocode_cache_path: str = Field(".geocode_cache.json", alias="GEOCODE_CACHE_PATH")
    # Set it and the geocode cache and its 1 req/s gate become shared across
    # replicas; unset keeps the process-local JSON file (see geocode_store.py).
    redis_url: str = Field("", alias="REDIS_URL")
    # Shared with the gateway; empty disables the check (see internal_auth.py).
    internal_api_key: str = Field("", alias="INTERNAL_API_KEY")

    # Read-only Prefect Cloud access for the admin dashboard's scheduler
    # panel. Unset leaves the panel saying "not configured" — the key stays
    # server-side, per the standing decision that Prefect stays out of the
    # browser.
    prefect_api_url: str = Field("", alias="PREFECT_API_URL")
    prefect_api_key: str = Field("", alias="PREFECT_API_KEY")


try:
    settings = Settings()
except ValidationError as e:
    missing = sorted(
        {str(err["loc"][0]) for err in e.errors() if err["type"] == "missing"}
    )
    sys.exit(
        "search config: missing required environment keys: "
        + ", ".join(missing)
        + "\n(.env is loaded from ../../.env relative to CWD — run from services/search)"
    )
