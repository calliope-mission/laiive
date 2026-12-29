from neo4j import GraphDatabase, READ_ACCESS, Query, unit_of_work
from neo4j.time import DateTime, Date, Time, Duration
import time
from config import settings
from loguru import logger

# The server stops a read that runs longer. It was passed to `run` as a keyword,
# which the driver takes as a query parameter called $timeout: nothing was limited.
READ_TIMEOUT_S = 8.0
# The network drops an idle connection and tells nobody, so the next read waits
# 15 s on each dead one. Seen live after 15 idle minutes from the dev box; in
# production 12 of the 17 turns that came 30 to 60 minutes after the last read
# were slow (docs/plans/done/chat-and-voice-limits.md, Findings). The driver's default
# is an hour. A new connection costs about half a second. The driver's
# `liveness_check_timeout` is no cure: its check waits on the dead one too.
CONNECTION_LIFETIME_S = 5 * 60
# A graph that cannot be reached: while Aura was paused each read tried for the
# driver's default 30 s, and a turn makes several.
CONNECT_TIMEOUT_S = 5
ACQUIRE_TIMEOUT_S = 10
RETRY_FOR_S = 5


def convert_neo4j_types(value):
    if isinstance(value, (DateTime, Date, Time)):
        return value.isoformat()
    elif isinstance(value, Duration):
        return str(value)
    elif isinstance(value, dict):
        return {k: convert_neo4j_types(v) for k, v in value.items()}
    elif isinstance(value, list):
        return [convert_neo4j_types(v) for v in value]
    return value


class Neo4jClient:
    def __init__(self):
        self._driver = GraphDatabase.driver(
            settings.neo4j_uri,
            auth=(settings.neo4j_user, settings.neo4j_password),
            connection_timeout=CONNECT_TIMEOUT_S,
            max_connection_lifetime=CONNECTION_LIFETIME_S,
            max_transaction_retry_time=RETRY_FOR_S,
            # Per *process*, and the retriever is the one service that runs
            # several replicas — the cap is a share of Aura's connection
            # budget, not this pod's appetite. A turn holds a session for one
            # read out of ~15 s dominated by OpenAI, so hold time is a small
            # fraction of the 40 threadpool slots. Env-tunable because Aura
            # Free's real ceiling is undocumented: lower it if load testing
            # produces ServiceUnavailable or acquisition timeouts.
            max_connection_pool_size=settings.neo4j_max_pool_size,
            connection_acquisition_timeout=ACQUIRE_TIMEOUT_S,
        )

    def execute_read_once(self, cypher: str, params: dict | None = None) -> list[dict]:
        """One attempt, no retry ladder — for typeahead lookups, where the next
        keystroke IS the retry and three backoff attempts would pin a
        threadpool slot answering a fragment nobody wants any more."""
        start = time.perf_counter()
        try:
            with self._driver.session(
                database=settings.neo4j_database, default_access_mode=READ_ACCESS
            ) as session:
                result = session.run(
                    Query(cypher, timeout=READ_TIMEOUT_S), params or {}
                )
                return [convert_neo4j_types(r.data()) for r in result]
        finally:
            logger.debug(
                f"Neo4j read took {int((time.perf_counter() - start) * 1000)}ms"
            )

    def execute_read(self, cypher: str, params: dict | None = None) -> list[dict]:
        """Chat reads, through a managed transaction.

        This used to be `execute_read_once` wrapped in a tenacity ladder that
        retried ServiceUnavailable, TransientError and SessionExpired with
        exponential backoff. The driver's own managed transaction retries that
        same set, which is the whole reason it exists, so the ladder was a
        second one nested inside the first — and the driver's knows about
        routing table refreshes and leader switches, which tenacity does not.
        A waking Aura is the case that matters here.
        """

        @unit_of_work(timeout=READ_TIMEOUT_S)
        def read(tx):
            return [convert_neo4j_types(r.data()) for r in tx.run(cypher, params or {})]

        start = time.perf_counter()
        try:
            with self._driver.session(
                database=settings.neo4j_database, default_access_mode=READ_ACCESS
            ) as session:
                return session.execute_read(read)
        finally:
            logger.debug(
                f"Neo4j read took {int((time.perf_counter() - start) * 1000)}ms"
            )


neo4j_client = Neo4jClient()
