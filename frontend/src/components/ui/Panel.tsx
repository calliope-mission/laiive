import { cn } from "@/lib/cn";

/** The card of the pro palette. The admin console and the promoter pages are both built from it. */
export function Panel({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <div
      className={cn(
        "rounded-[20px] border border-pro-border bg-pro-card",
        className,
      )}
    >
      {children}
    </div>
  );
}
