-- The Models tab became the Experiments tab (X4 of
-- docs/plans/evals-and-monitoring.md): the gateway's /models route is gone,
-- and admin_experiments (migration 38) returns the bench runs as this did, so
-- nothing reads admin_model_bench. The table model_bench_runs stays.
--
-- Push after the gateway that no longer calls it is deployed.
--
-- Numbering: 38 is experiment_runs. This is 39.

drop function public.admin_model_bench(integer);
