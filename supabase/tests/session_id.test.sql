-- Behaviour check for 20261108000036_session_id.sql: conversation_logs takes a
-- session id or none, refuses a malformed one, and the rows written before the
-- column existed stay as they were.
--
-- Run it (Docker, ~20s, touches nothing outside the container):
--
--   MSYS_NO_PATHCONV=1 docker run --rm -d --name laiive-mig-test \
--     -v "$PWD/supabase:/sb:ro" -e POSTGRES_PASSWORD=x postgres:16-alpine
--   docker exec -i laiive-mig-test psql -U postgres -v ON_ERROR_STOP=1 -q \
--     < supabase/tests/session_id.test.sql
--   docker rm -f laiive-mig-test
--
-- Every check is an assert; a failure aborts under ON_ERROR_STOP=1.

\set ON_ERROR_STOP on

\i /sb/migrations/20260813000006_conversation_logs.sql

insert into public.conversation_logs (request_id, user_role, route)
values ('before', 'anon', '/api/chat/stream');

\i /sb/migrations/20261108000036_session_id.sql

do $$
begin
  assert (select data_type from information_schema.columns
           where table_name = 'conversation_logs' and column_name = 'session_id') = 'uuid',
    'session_id is a uuid';
  assert (select session_id from public.conversation_logs where request_id = 'before') is null,
    'an old row has no session';

  insert into public.conversation_logs (request_id, user_role, route, session_id)
  values ('with', 'anon', '/api/chat/stream', '0b6f9a52-3c1e-4d7a-9b2f-5e8c1a4d7f30'),
         ('without', 'anon', '/api/chat/stream', null);
  assert (select count(*) from public.conversation_logs
           where session_id = '0b6f9a52-3c1e-4d7a-9b2f-5e8c1a4d7f30') = 1,
    'a session id is kept';

  begin
    insert into public.conversation_logs (request_id, user_role, route, session_id)
    values ('bad', 'anon', '/api/chat/stream', 'not-a-uuid');
    assert false, 'a malformed session id must be refused';
  exception when invalid_text_representation then null;
  end;
  raise notice 'PASS session_id';
end $$;
