export function EventCardSkeleton() {
  return (
    <div className="overflow-hidden rounded-[20px] border border-[var(--border)] bg-[var(--surface)]">
      <div className="aspect-[3/4] w-full animate-pulse bg-[var(--surface-elevated)]" />
      <div className="space-y-2.5 p-4">
        <div className="h-3 w-24 animate-pulse rounded-full bg-[var(--surface-elevated)]" />
        <div className="h-4 w-4/5 animate-pulse rounded-full bg-[var(--surface-elevated)]" />
        <div className="h-3 w-2/3 animate-pulse rounded-full bg-[var(--surface-elevated)]" />
        <div className="mt-3 flex items-center justify-between border-t border-[var(--border-subtle)] pt-3">
          <div className="h-4 w-16 animate-pulse rounded-full bg-[var(--surface-elevated)]" />
          <div className="h-3 w-20 animate-pulse rounded-full bg-[var(--surface-elevated)]" />
        </div>
      </div>
    </div>
  );
}

export function TableRowSkeleton({ cols = 6 }: { cols?: number }) {
  return (
    <tr className="border-t border-[var(--border)]">
      {Array.from({ length: cols }).map((_, idx) => (
        <td key={idx} className="px-4 py-3.5">
          <div className="h-4 w-full max-w-[140px] animate-pulse rounded-full bg-[var(--surface-elevated)]" />
        </td>
      ))}
    </tr>
  );
}

export function MetricStripSkeleton({ count = 4 }: { count?: number }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {Array.from({ length: count }).map((_, idx) => (
        <div key={idx} className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4">
          <div className="h-3 w-24 animate-pulse rounded-full bg-[var(--surface-elevated)]" />
          <div className="mt-3 h-7 w-20 animate-pulse rounded-lg bg-[var(--surface-elevated)]" />
        </div>
      ))}
    </div>
  );
}
