import { statusStyles } from "@ssnsnuc/design-tokens";

const TONE_CLASSES: Record<string, string> = {
  success: "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
  warning: "border-amber-500/30 bg-amber-500/10 text-amber-800 dark:text-amber-300",
  danger: "border-red-500/30 bg-red-500/10 text-red-700 dark:text-red-300",
  info: "border-sky-500/30 bg-sky-500/10 text-sky-700 dark:text-sky-300",
  muted: "border-[var(--border)] bg-[var(--surface-elevated)] text-[var(--text-secondary)]",
};

export function StatusBadge({ status, label }: { status: string; label?: string }) {
  const key = status.toUpperCase() as keyof typeof statusStyles;
  const meta = statusStyles[key];
  const tone = meta?.tone || "muted";
  const text = label || meta?.label || status.replace(/_/g, " ");

  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-bold tracking-tight ${
        TONE_CLASSES[tone] || TONE_CLASSES.muted
      }`}
    >
      {text}
    </span>
  );
}
