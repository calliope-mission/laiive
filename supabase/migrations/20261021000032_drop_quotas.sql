-- Drop the quota tables of 20260813000005 (plans/repo-cleanup.md, phase 6).
-- They were the durable definition the gateway would read "once per-user
-- overrides matter". Nothing ever read them: the gateway's limits come from
-- its RATE_LIMIT_* env config. A per-user override can bring a table back
-- the day one is needed. Dropping a table drops its policies with it.
--
-- Numbering: 31 is user places. This is 32.

drop table public.user_quotas;
drop table public.role_quotas;
