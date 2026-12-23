import { Link } from "react-router-dom";
import { useHomework } from "@/admin/api/console";
import { useReviewSets } from "@/admin/reviews/reviews";
import { A } from "@/admin/strings";
import { adminWhen, PageHead } from "@/admin/ui";
import { Badge } from "@/components/ui/Badge";
import { Panel } from "@/components/ui/Panel";
import { Label } from "@/components/ui/Label";

const R = A.reviews;

/** Every set to review, one row each: service, name, how many wait, the newest. */
export function ReviewsTab() {
  const sets = useReviewSets();
  const { data } = useHomework();
  return (
    <>
      <PageHead title={R.title} />
      <Panel className="overflow-hidden">
        <table className="w-full border-collapse text-md">
          <thead>
            <tr className="border-b border-pro-border text-left">
              <th className="px-5 py-2"><Label>{R.colService}</Label></th>
              <th className="px-5 py-2"><Label>{R.colReview}</Label></th>
              <th className="px-5 py-2 text-right"><Label>{R.colWaiting}</Label></th>
              <th className="px-5 py-2"><Label>{R.colNewest}</Label></th>
            </tr>
          </thead>
          <tbody>
            {sets.map((set) => (
              <tr key={set.to} className="border-b border-pro-border last:border-b-0 hover:bg-pro-elevated">
                <td className="px-5 py-3"><Badge>{R.services[set.service]}</Badge></td>
                <td className="px-5 py-3">
                  <Link
                    to={set.to}
                    className="font-medium text-pro-fg underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pro-accent"
                  >
                    {set.name}
                  </Link>
                  {set.note && <div className="text-xs text-pro-dim">{set.note}</div>}
                </td>
                <td className="px-5 py-3 text-right tabular-nums">{set.waiting ?? "—"}</td>
                <td className="px-5 py-3 text-pro-muted">{adminWhen(set.newest, false)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Panel>
      {data && <p className="text-sm text-pro-dim">{R.labeled(data.counts.labeled_7d, data.counts.labeled)}</p>}
    </>
  );
}
