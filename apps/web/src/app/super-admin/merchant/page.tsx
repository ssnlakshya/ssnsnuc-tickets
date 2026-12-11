"use client";

import Link from "next/link";
import { QrCode } from "lucide-react";

export default function SuperAdminMerchantPage() {
  return (
    <div className="mx-auto max-w-2xl space-y-4 rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 shadow-sm sm:p-8">
      <div className="inline-flex items-center gap-2 rounded-full bg-[#f3effd] px-3 py-1 text-xs font-bold text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]">
        <QrCode className="h-3.5 w-3.5" /> Event-Specific Payment QR Architecture
      </div>
      <h1 className="text-xl font-black tracking-tight sm:text-2xl">Centralized Merchant Payments Disabled</h1>
      <p className="text-sm leading-relaxed text-[var(--text-secondary)]">
        Student payments strictly use each event&apos;s own Payment QR Code uploaded by its Event Admin. There is no centralized merchant QR or fallback payment account.
      </p>
      <Link
        href="/super-admin/events"
        className="inline-flex rounded-full bg-[#6b3df0] px-5 py-2.5 text-xs font-bold text-white hover:bg-[#5a2ee0]"
      >
        View Platform Events
      </Link>
    </div>
  );
}
