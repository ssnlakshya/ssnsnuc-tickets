"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, Save } from "lucide-react";
import { ApiClientError } from "@ssnsnuc/api-client";
import type { OrganizationSummary } from "@ssnsnuc/shared-types";
import { api } from "@/lib/api";

export default function ClubProfilePage() {
  const qc = useQueryClient();
  const [selectedOrgId, setSelectedOrgId] = useState("");
  const [description, setDescription] = useState("");
  const [contactEmail, setContactEmail] = useState("");
  const [contactPhone, setContactPhone] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const { data: myOrgs, isLoading } = useQuery<OrganizationSummary[]>({
    queryKey: ["club-profile-mine"],
    queryFn: async () => {
      const list = await api.get<OrganizationSummary[]>("/api/v1/organizations/mine");
      if (list.length && !selectedOrgId) {
        setSelectedOrgId(list[0].id);
        setDescription(list[0].description || "");
        setContactEmail(list[0].contact_email || "");
        setContactPhone(list[0].contact_phone || "");
      }
      return list;
    },
  });

  const activeOrg = (myOrgs || []).find((o) => o.id === selectedOrgId) || myOrgs?.[0];

  const updateMutation = useMutation({
    mutationFn: () =>
      api.patch<OrganizationSummary>(`/api/v1/organizations/${activeOrg?.id}`, {
        description: description || undefined,
        contact_email: contactEmail || undefined,
        contact_phone: contactPhone || undefined,
      }),
    onSuccess: () => {
      setMsg("Club profile updated.");
      setErr(null);
      qc.invalidateQueries({ queryKey: ["club-profile-mine"] });
    },
    onError: (e) => setErr(e instanceof ApiClientError ? e.message : "Failed to update club profile."),
  });

  if (isLoading) {
    return <div className="h-40 animate-pulse rounded-3xl bg-[var(--surface)]" />;
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-black tracking-tight">Club Profile &amp; Contact Settings</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          Manage your club&apos;s public description and point-of-contact details. Organization assignment is managed by Super Admin.
        </p>
      </div>

      {activeOrg ? (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            updateMutation.mutate();
          }}
          className="space-y-4 rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 shadow-sm"
        >
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#f3effd] text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]">
              <Building2 className="h-5 w-5" />
            </div>
            <div>
              <div className="text-lg font-black">{activeOrg.name}</div>
              <div className="text-xs text-[var(--text-secondary)]">
                @{activeOrg.slug} · {activeOrg.institution} · {activeOrg.verification_status}
              </div>
            </div>
          </div>

          {msg && <div className="rounded-xl bg-emerald-500/10 p-3 text-xs text-emerald-700 dark:text-emerald-400">{msg}</div>}
          {err && <div className="rounded-xl bg-red-500/10 p-3 text-xs text-red-600 dark:text-red-400">{err}</div>}

          <div>
            <label className="mb-1 block text-xs font-semibold uppercase text-[var(--text-secondary)]">Description</label>
            <textarea
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3 text-sm"
            />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-[var(--text-secondary)]">Contact Email</label>
              <input
                type="email"
                value={contactEmail}
                onChange={(e) => setContactEmail(e.target.value)}
                className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-[var(--text-secondary)]">Contact Phone</label>
              <input
                value={contactPhone}
                onChange={(e) => setContactPhone(e.target.value)}
                className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={updateMutation.isPending}
            className="inline-flex items-center gap-2 rounded-full bg-[#6b3df0] px-6 py-2.5 text-xs font-bold text-white"
          >
            <Save className="h-4 w-4" />
            {updateMutation.isPending ? "Saving..." : "Save Club Profile"}
          </button>
        </form>
      ) : (
        <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-8 text-center text-sm text-[var(--text-secondary)]">
          No club organization is currently assigned to your account.
        </div>
      )}
    </div>
  );
}
