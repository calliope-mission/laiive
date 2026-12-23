/**
 * The review sets the Reviews tab lists (docs/plans/admin-reviews.md): each one
 * tagged with its service, its name and the date of its newest item. A new set
 * is one more entry here and one more route under /admin/reviews.
 */
import type { DiscoverySource } from "@shared/protocol";
import { useReports } from "@/admin/api/admin";
import { useExtractionCases, useHomework, type HomeworkItem } from "@/admin/api/console";
import { useCities, useReviewItems, useSources } from "@/admin/api/review";
import { A } from "@/admin/strings";

export type Service = "retriever" | "search" | "publisher";

export interface ReviewSet {
  service: Service;
  name: string;
  /** Under /admin/reviews. */
  to: string;
  /** null while counting, or when the service cannot be reached (`note` says why). */
  waiting: number | null;
  newest: string | null;
  note?: string;
}

export const ANSWER_KINDS: HomeworkItem["kind"][] = ["down", "error", "empty"];

/** Sweep reports still in dry run: a backfill report has nothing to approve. */
export const SWEEPS_WAITING = "dry_run";

/** A source the probe made active that nobody has looked at yet. */
export function unreviewed(source: DiscoverySource): boolean {
  return source.registry_status === "active" && !source.last_reviewed_at;
}

export function newest(dates: (string | null | undefined)[]): string | null {
  let best: string | null = null;
  for (const date of dates) {
    if (date && (best === null || Date.parse(date) > Date.parse(best))) best = date;
  }
  return best;
}

export function useReviewSets(): ReviewSet[] {
  const homework = useHomework();
  const cities = useCities();
  // ponytail: the first city only (Bergamo is the one with a queue); count each
  // city with useQueries when a second one gets one.
  const city = cities.data?.[0] ?? "";
  const events = useReviewItems(city, "pending");
  const sources = useSources(city);
  const reports = useReports(SWEEPS_WAITING);
  const extraction = useExtractionCases();
  const local = (failed: boolean) => (failed || cities.isError ? A.reviews.localOnly : undefined);

  const queue = homework.data?.queue ?? [];
  const answers: ReviewSet[] = ANSWER_KINDS.map((kind) => {
    const items = queue.filter((item) => item.kind === kind);
    return {
      service: "retriever",
      name: A.reviews.sets[kind],
      to: `answers/${kind}`,
      waiting: homework.data ? items.length : null,
      newest: newest(items.map((item) => item.created_at)),
      note: homework.isError ? A.console.failed : undefined,
    };
  });
  return [
    ...answers,
    {
      service: "search",
      name: A.reviews.sets.events(city || "—"),
      to: "events",
      waiting: events.data?.length ?? null,
      newest: newest((events.data ?? []).map((item) => item.created_at)),
      note: local(events.isError),
    },
    {
      service: "search",
      name: A.reviews.sets.sources(city || "—"),
      to: "sources",
      waiting: sources.data ? sources.data.filter(unreviewed).length : null,
      newest: newest((sources.data ?? []).map((source) => source.updated_at)),
      note: local(sources.isError),
    },
    {
      service: "search",
      name: A.reviews.sets.sweeps,
      to: "sweeps",
      waiting: reports.data?.length ?? null,
      newest: newest((reports.data ?? []).map((report) => report.created_at)),
      note: reports.isError ? A.reviews.localOnly : undefined,
    },
    {
      service: "publisher",
      name: A.reviews.sets.extraction,
      to: "extraction",
      waiting: extraction.data ? extraction.data.filter((item) => !item.expect).length : null,
      newest: newest((extraction.data ?? []).map((item) => item.created_at)),
      note: extraction.isError ? A.console.failed : undefined,
    },
  ];
}
