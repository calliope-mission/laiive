-- An end date for every row that tells of a person (docs/plans/privacy-page.md).
--
-- The privacy page says 90 days for a chat and its answer, and one year for the
-- few that are studied: a thumbs-down, a label, a publish that was not a clean
-- create or edit. Migrations 20, 27 and 33 kept those with no end at all, and
-- nothing ever deleted the feedback or the labels (owner, 2026-12-31).
--
-- Scheduling under an existing job name replaces that job. The oldest row is of
-- August 2026, so the one-year half deletes nothing before August 2027.
--
-- Numbering: 40 is the extraction cases. This is 41.

select cron.schedule(
    'retention-conversation-logs',
    '45 4 * * *',
    $$
  delete from public.conversation_logs c
   where c.created_at < now() - interval '1 year'
      or (
       c.created_at < now() - interval '90 days'
       and not exists (
         select 1 from public.turn_feedback f
          where f.request_id = c.request_id and f.rating = 'down'
       )
       and not exists (
         select 1 from public.eval_labels l where l.request_id = c.request_id
       )
     )
    $$
);

select cron.schedule(
    'retention-eval-records',
    '50 4 * * *',
    $$
  delete from public.eval_records e
   where e.created_at < now() - interval '1 year'
      or (
       e.created_at < now() - interval '90 days'
       and not exists (
         select 1 from public.turn_feedback f
          where f.request_id = e.request_id and f.rating = 'down'
       )
       and not exists (
         select 1 from public.eval_labels l where l.request_id = e.request_id
       )
     )
    $$
);

select cron.schedule(
    'retention-push-records',
    '55 4 * * *',
    $$
  delete from public.push_records
   where created_at < now() - interval '1 year'
      or (
       created_at < now() - interval '90 days'
       and writer_verdict in ('created', 'updated')
     )
    $$
);

select cron.schedule(
    'retention-turn-feedback',
    '5 5 * * *',
    $$
  delete from public.turn_feedback where created_at < now() - interval '1 year'
    $$
);

-- A label goes with its turn: its note can quote the question, and a label
-- given late would outlive the year. The 90 days spare a label whose turn was
-- never logged.
select cron.schedule(
    'retention-eval-labels',
    '10 5 * * *',
    $$
  delete from public.eval_labels l
   where l.created_at < now() - interval '90 days'
     and not exists (
       select 1 from public.conversation_logs c where c.request_id = l.request_id
     )
    $$
);

-- An address somebody typed for a person who never came. An accepted
-- invitation is the organisation's history and stays (owner, 2027-01-01).
select cron.schedule(
    'retention-organization-invitations',
    '15 5 * * *',
    $$
  delete from public.organization_invitations
   where accepted_at is null and expires_at < now() - interval '90 days'
    $$
);
