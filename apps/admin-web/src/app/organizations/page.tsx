"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, CheckCircle2, Plus } from "lucide-react";
import { ApiClientError } from "@ssnsnuc/api-client";
import type { OrganizationSummary } from "@ssnsnuc/shared-types";
import { adminApi } from "@/lib/api";
import { useAdminAuth } from "@/components/providers";

export default function AdminOrganizationsPage() {
  const { user } = useAdminAuth();
  const qc = useQueryClient();
  const perms = new Set(user?.permissions || []);
  const canCreateOrg = perms.has("org:approve");

  const [showCreate, setShowCreate] = useState(false);
  const [name, setName] = useState("");
  const [orgType, setOrgType] = useState("TECHNICAL_CLUB");
  const [institution, setInstitution] = useState("SSN");
  const [description, setDescription] = useState("");
  const [contactEmail, setContactEmail] = useState("");
  const [error, setError] = useState<string | null>(null);

  const { data: orgs, isLoading } = useQuery<OrganizationSummary[]>({
    queryKey: ["admin-orgs"],
    queryFn: () => adminApi.get<OrganizationSummary[]>("/api/v1/organizations"),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      adminApi.post<OrganizationSummary>("/api/v1/organizations", {
        name,
        org_type: orgType,
        institution,
        description,
        contact_email: contactEmail || undefined,
      }),
    onSuccess: () => {
      setShowCreate(false);
      setName("");
      setDescription("");
      setContactEmail("");
      setError(null);
      qc.invalidateQueries({ queryKey: ["admin-orgs"] });
    },
    onError: (err) => {
      setError(err instanceof ApiClientError ? err.message : "Failed to create organization.");
    },
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Clubs &amp; Organizations</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Verified student clubs, technical chapters, departments, and festival teams.
          </p>
        </div>
        {canCreateOrg && (
          <button
            type="button"
            onClick={() => setShowCreate((s) => !s)}
            className="inline-flex items-center gap-2 rounded-full bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-500"
          >
            <Plus className="h-4 w-4" />
            New Organization
          </button>
        )}
      </div>

      {showCreate && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createMutation.mutate();
          }}
          className="space-y-4 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5"
        >
          <h2 className="font-bold">Create Organization</h2>
          {error && <div className="rounded-xl bg-red-500/10 p-3 text-xs text-red-400">{error}</div>}
          <div className="grid gap-4 sm:grid-cols-3">
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Organization name"
              className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
            />
            <select
              value={orgType}
              onChange={(e) => setOrgType(e.target.value)}
              className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
            >
              <option value="CLUB">Club</option>
              <option value="TECHNICAL_CLUB">Technical Club</option>
              <option value="CULTURAL_CLUB">Cultural Club</option>
              <option value="DEPARTMENT">Department</option>
              <option value="COMMITTEE">Committee</option>
              <option value="FESTIVAL_TEAM">Festival Team</option>
            </select>
            <select
              value={institution}
              onChange={(e) => setInstitution(e.target.value)}
              className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
            >
              <option value="SSN">SSN</option>
              <option value="SNUC">SNUC</option>
              <option value="BOTH">SSN &amp; SNUC</option>
            </select>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <input
              value={contactEmail}
              onChange={(e) => setContactEmail(e.target.value)}
              placeholder="Contact email"
              className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
            />
            <input
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Short description"
              className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
            />
          </div>
          <button
            type="submit"
            disabled={createMutation.isPending}
            className="rounded-full bg-indigo-600 px-5 py-2 text-xs font-semibold text-white"
          >
            {createMutation.isPending ? "Saving..." : "Create Organization"}
          </button>
        </form>
      )}

      {isLoading ? (
        <div className="h-40 animate-pulse rounded-2xl bg-[var(--surface)]" />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {(orgs || []).map((org) => (
            <div key={org.id} className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1 rounded-full bg-indigo-500/15 px-2.5 py-0.5 text-[11px] font-bold text-indigo-400">
                  <Building2 className="h-3 w-3" /> {org.institution}
                </span>
                <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-400">
                  <CheckCircle2 className="h-3.5 w-3.5" /> {org.verification_status}
                </span>
              </div>
              <h3 className="mt-3 text-base font-bold">{org.name}</h3>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">{org.description || "No description"}</p>
              <div className="mt-3 text-[11px] text-[var(--text-secondary)]">Slug: {org.slug}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
