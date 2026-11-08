-- The session id (docs/plans/evals-and-monitoring.md, "Session id"): one chat
-- conversation, a random uuid the browser mints and keeps in sessionStorage
-- beside the messages. It joins the turns of one conversation, as request_id
-- joins the halves of one turn. No IP, no user agent, no fingerprint.
--
-- The gateway writes it from the x-session-id header, which it keeps only when
-- it is one uuid v4; anything else is stored as null. The uuid type refuses a
-- malformed value here too. eval_records reaches it on request_id.
--
-- Retention: the nightly jobs of migrations 20 and 33 delete whole rows, so
-- the column goes with its row and needs no rule of its own. No index until
-- something reads by session.
--
-- Numbering: 35 is the model bench. This is 36.

alter table public.conversation_logs add column session_id uuid;
