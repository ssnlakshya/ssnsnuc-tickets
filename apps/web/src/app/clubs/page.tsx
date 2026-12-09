"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Building2, CheckCircle2 } from "lucide-react";
import type { OrganizationSummary } from "@ssnsnuc/shared-types";
import { api } from "@/lib/api";

export default function ClubsDirectoryPage() {
  const { data: orgs, isLoading } = useQuery<OrganizationSummary[]>({
    queryKey: ["public-clubs"],
    queryFn: () => api.get<OrganizationSummary[]>("/api/v1/organizations"),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-black tracking-tight sm:text-3xl">Campus Clubs &amp; Chapters</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          Verified student organizations across SSN College of Engineering and Shiv Nadar University Chennai.
        </p>
      </div>

      {isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-36 animate-pulse rounded-2xl bg-[var(--surface)]" />
          ))}
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {(orgs || []).map((org) => (
            <Link
              key={org.id}
              href={`/clubs/${org.slug}`}
              className="group rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm transition hover:border-[#6b3df0]"
            >
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1 rounded-full bg-[#f3effd] px-2.5 py-0.5 text-[11px] font-bold text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]">
                  <Building2 className="h-3 w-3" /> {org.institution}
                </span>
                <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-600 dark:text-emerald-400">
                  <CheckCircle2 className="h-3.5 w-3.5" /> {org.verification_status}
                </span>
              </div>
              <h2 className="mt-3 text-lg font-black group-hover:text-[#6b3df0]">{org.name}</h2>
              <p className="mt-1 line-clamp-2 text-xs text-[var(--text-secondary)]">
                {org.description || "Official campus organization hosting SSN & SNUC events."}
              </p>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
