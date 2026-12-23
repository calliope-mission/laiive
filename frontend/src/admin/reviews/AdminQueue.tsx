import { useState } from "react";
import { Link } from "react-router-dom";
import { useReports, type ReportSummary } from "@/admin/api/admin";
import { AdminStats } from "@/admin/reviews/AdminStats";
import { SWEEPS_WAITING } from "@/admin/reviews/reviews";
import { A } from "@/admin/strings";
import { AdminButton, adminWhen, Empty, PageHead, statusTone } from "@/admin/ui";
import { Badge } from "@/components/ui/Badge";
import { Panel } from "@/components/ui/Panel";

/** Sweeps only: a backfill report has no candidates to review. */
const WAITING = SWEEPS_WAITING;

function num(stats: ReportSummary["stats"], key: string): number | null {
  const value = stats?.[key];
  return typeof value === "number" ? value : null;
}

function Row({ report }: { report: ReportSummary }) {
  const isSweep = report.kind === "sweep";
  const found = num(report.stats, "new");
  const credits = num(report.stats, "tavily_credits");
  return (
    <Link
      to={`/admin/reviews/sweeps/${report.id}`}
      className="grid grid-cols-[1fr_auto] items-center gap-x-4 gap-y-1 border-b border-pro-border px-5 py-4 transition-colors last:border-b-0 hover:bg-pro-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pro-accent sm:grid-cols-[1.4fr_.8fr_.6fr_.6fr_auto]"
    >
      <span className="truncate font-bebas text-xl leading-none tracking-[0.03em] text-pro-fg">
        {report.city ?? A.queue.backfillKind}
      </span>
      <span className="text-sm tabular-nums text-pro-muted">
        {adminWhen(report.created_at, false)}
      </span>
      <span className="hidden text-sm tabular-nums text-pro-muted sm:block">
        {isSweep && found !== null ? `${found} new` : "—"}
      </span>
      <span className="hidden text-sm tabular-nums text-pro-dim sm:block">
        {credits !== null ? `${credits} cr` : "—"}
      </span>
      <Badge tone={statusTone(report.status)}>{A.status[report.status] ?? report.status}</Badge>
    </Link>
  );
}

export default function AdminQueue() {
  const [onlyWaiting, setOnlyWaiting] = useState(true);
  const { data, isLoading, isError, refetch } = useReports(onlyWaiting ? WAITING : "");

  return (
    <div className="mx-auto flex w-full max-w-5xl flex-col gap-4">
      <PageHead title={A.queue.heading} />
      <AdminStats />

      <div className="flex gap-2">
        <AdminButton
          variant={onlyWaiting ? "primary" : "quiet"}
          onClick={() => setOnlyWaiting(true)}
          aria-pressed={onlyWaiting}
        >
          {A.queue.waiting}
        </AdminButton>
        <AdminButton
          variant={onlyWaiting ? "quiet" : "primary"}
          onClick={() => setOnlyWaiting(false)}
          aria-pressed={!onlyWaiting}
        >
          {A.queue.all}
        </AdminButton>
      </div>

      <Panel className="overflow-hidden">
        {isLoading && <Empty>{A.queue.loading}</Empty>}
        {isError && (
          <Empty>
            <p className="mb-3">{A.queue.failed}</p>
            <AdminButton onClick={() => refetch()}>{A.queue.retry}</AdminButton>
          </Empty>
        )}
        {data?.length === 0 && (
          <Empty>{onlyWaiting ? A.queue.empty : A.queue.emptyAll}</Empty>
        )}
        {data?.map((report) => <Row key={report.id} report={report} />)}
      </Panel>
    </div>
  );
}
