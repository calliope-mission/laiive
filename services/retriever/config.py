import sys

from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    neo4j_uri: str = Field(..., alias="NEO4J_URI")
    neo4j_user: str = Field(..., alias="NEO4J_USERNAME")
    neo4j_password: str = Field(..., alias="NEO4J_PASSWORD")
    neo4j_database: str = Field("neo4j", alias="NEO4J_DATABASE")
    # Per replica. 4 retriever pods x 16 + pusher 5 + search 5 = 74 connections.
    neo4j_max_pool_size: int = Field(16, alias="NEO4J_MAX_POOL_SIZE")
    # Shared with the gateway; empty disables the check (see internal_auth.py).
    internal_api_key: str = Field("", alias="INTERNAL_API_KEY")

    openai_api_key: str = Field(..., alias="OPENAI_API_KEY")
    # The model bench only (tests/support/bench_plugin.py, docs/plans/done/model-bench.md).
    # Local: never a Fly secret, never in compose. No production call reads it.
    openrouter_api_key: str = Field("", alias="OPENROUTER_API_KEY")

    # The classifier and clarifier on Claude (llm_utils.AnthropicChat).
    anthropic_api_key: str = Field("", alias="ANTHROPIC_API_KEY")

    # Models per role, picked off the model bench (owner, 2026-11-07,
    # docs/plans/done/model-bench.md step 9): fast classifier, correctness-critical
    # Cypher long tail, tone-critical composer. The composer moved from Terra to
    # Luna (owner, 2026-11-11): E3 of docs/plans/done/evals-and-monitoring.md found
    # them level, 38% cheaper a run. The containers carry no root .env
    # and no *_MODEL Fly secret (docs/deploy.md 2), so these literals ARE production.
    # Neither OpenAI model has a dated snapshot yet; pin one when it does, since
    # every caller here swallows a bad reply and drift degrades output silently.
    # A `claude-` name goes to Anthropic. Rollback with no deploy:
    # `make models-rollback TO=luna|haiku` (the Makefile has the secrets).
    classifier_model: str = Field("claude-haiku-5-5", alias="CLASSIFIER_MODEL")
    query_builder_model: str = Field("gpt-6-luna", alias="QUERY_BUILDER_MODEL")
    composer_model: str = Field("gpt-6-luna", alias="COMPOSER_MODEL")
    # reasoning_effort as the bench ran them; empty sends none (gpt-4o, and
    # Claude ignores it). "none" lets a reasoning model take the temperature.
    classifier_reasoning: str = Field("", alias="CLASSIFIER_REASONING")
    query_builder_reasoning: str = Field("low", alias="QUERY_BUILDER_REASONING")
    composer_reasoning: str = Field("none", alias="COMPOSER_REASONING")
    embeddings_model: str = Field("text-embedding-3-small", alias="EMBEDDINGS_MODEL")
    # Voice input is public (anonymous callers included), so the model choice
    # and the size cap in laiive_shared.speech are both cost decisions.
    whisper_model: str = Field("whisper-1", alias="WHISPER_MODEL")

    # Safety: OpenAI moderation endpoint (free) + regex Cypher guard.
    # The OpenRouter/LlamaGuard layer is gone (R3 — it never executed).
    enable_moderation: bool = Field(True, alias="ENABLE_MODERATION")

    # Eval records (the answer side of a turn, joins conversation_logs on
    # request_id). Empty URL disables the write — local runs and tests.
    supabase_url: str = Field("", alias="SUPABASE_URL")
    supabase_service_role_key: str = Field("", alias="SUPABASE_SERVICE_ROLE_KEY")

    # Tracing into Arize Phoenix (laiive_shared.tracing). Off unless asked for.
    # The endpoint default is the local `make phoenix` container; Phoenix Cloud
    # or a hosted collector needs the key as well.
    phoenix_enabled: bool = Field(False, alias="PHOENIX_ENABLED")
    phoenix_collector_endpoint: str = Field(
        "http://localhost:6006", alias="PHOENIX_COLLECTOR_ENDPOINT"
    )
    phoenix_api_key: str = Field("", alias="PHOENIX_API_KEY")

    model_config = SettingsConfigDict(
        env_file="../../.env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Query settings
    max_results_limit: int = 10  # cards the composer reads and the chat shows first
    # Rows a search fetches; the chat reveals them ten at a time ("show more").
    # A search that hits it is reported as capped, so the count reads "50+".
    fetch_results_limit: int = 50
    vector_k: int = 20
    vector_score_threshold: float = 0.70

    # LLM settings
    llm_temperature_composer: float = 0.7
    llm_temperature_classifier: float = 0.0

    # Location settings
    location_min_events: int = 5
    # Rings a distance search grows through until one holds min_events (owner,
    # 2026-10-14): start close, so "near me" in a dense centre answers from the
    # street and not the city. The last ring is the cap.
    location_radius_steps: list[float] = [
        1.0,
        2.0,
        3.0,
        5.0,
        10.0,
        15.0,
        20.0,
        30.0,
        50.0,
    ]
    # A city the graph holds, asked for with no distance ("in Bergamo"), is
    # searched with the towns around it: its rings start here (owner,
    # 2026-11-12). "near X" and a typed distance keep their own ring.
    city_default_radius_km: float = 20.0
    # Under this ring the reply offers to look further, and the chat offers the
    # next ring as a chip.
    location_offer_wider_below_km: float = 10.0
    # A venue whose pin is only its city's centroid is "somewhere in this city",
    # not "here". It stays findable but sorts behind anything actually located,
    # by adding this to its sort key only — the distance_km on the card stays
    # the true one. See laiive_shared.geocode / v.geocode_precision.
    location_centroid_penalty_km: float = 5.0
    # A named place that is not a City node ("Kreuzberg") is resolved to a
    # bounding box. Neighbourhoods measure 2.8 km across the diagonal at the
    # median and 6.5 km at p90, measured over 22 places (the bake-off harness
    # that produced the number is deleted; it is in git history). This ceiling is not about them: it is where a
    # "place" stops being one, so a region or a country cannot quietly become a
    # box containing the entire graph. Berlin's own municipality is ~50 km.
    named_place_max_diagonal_km: float = 60.0

    # Only read when the named-place fallback geocodes; the geocoder is shared
    # with the writers so a venue looked up there is already cached here.
    geocode_cache_path: str = Field(".geocode_cache.json", alias="GEOCODE_CACHE_PATH")
    redis_url: str = Field("", alias="REDIS_URL")


try:
    settings = Settings()
except ValidationError as e:
    missing = sorted(
        {str(err["loc"][0]) for err in e.errors() if err["type"] == "missing"}
    )
    sys.exit(
        "retriever config: missing required environment keys: "
        + ", ".join(missing)
        + "\n(.env is loaded from ../../.env relative to CWD — run from services/retriever)"
    )
