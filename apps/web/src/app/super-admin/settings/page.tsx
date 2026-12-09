"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Settings } from "lucide-react";
import { api } from "@/lib/api";

export default function SuperAdminSettingsPage() {
  const qc = useQueryClient();
  const [domain, setDomain] = useState("");
  const [institution, setInstitution] = useState<"SSN" | "SNUC">("SSN");

  const { data: domains } = useQuery<Array<{ id: string; domain: string; institution: string; is_active: boolean }>>({
    queryKey: ["sa-inst-domains"],
    queryFn: () => api.get("/api/v1/admin/institutional-domains"),
  });

  const { data: flags } = useQuery<Array<{ key: string; is_enabled: boolean; description?: string }>>({
    queryKey: ["sa-feature-flags"],
    queryFn: () => api.get("/api/v1/admin/feature-flags"),
  });

  const { data: policies } = useQuery<Array<{ key: string; value_json: Record<string, unknown>; description?: string }>>({
    queryKey: ["sa-policies"],
    queryFn: () => api.get("/api/v1/admin/policies"),
  });

  const addDomainMutation = useMutation({
    mutationFn: () => api.post("/api/v1/admin/institutional-domains", { domain, institution, is_active: true }),
    onSuccess: () => {
      setDomain("");
      qc.invalidateQueries({ queryKey: ["sa-inst-domains"] });
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-black tracking-tight">Platform Settings &amp; Policies</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          Inspect active institutional email domains, booking/verification policies, and feature flags.
        </p>
      </div>

      <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
        <h2 className="flex items-center gap-2 text-sm font-black">
          <Settings className="h-4 w-4 text-[#6b3df0]" /> Institutional Email Domains
        </h2>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            addDomainMutation.mutate();
          }}
          className="mt-3 flex flex-wrap gap-2"
        >
          <input
            required
            value={domain}
            onChange={(e) => setDomain(e.target.value)}
            placeholder="e.g. ssn.edu.in"
            className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs"
          />
          <select
            value={institution}
            onChange={(e) => setInstitution(e.target.value as "SSN" | "SNUC")}
            className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs"
          >
            <option value="SSN">SSN</option>
            <option value="SNUC">SNUC</option>
          </select>
          <button type="submit" className="rounded-full bg-[#6b3df0] px-4 py-2 text-xs font-bold text-white">
            Save Domain
          </button>
        </form>
        <div className="mt-4 flex flex-wrap gap-2">
          {(domains || []).map((d) => (
            <span key={d.id} className="rounded-full bg-[#f3effd] px-3 py-1 text-xs font-bold text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]">
              {d.domain} ({d.institution})
            </span>
          ))}
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
          <h2 className="mb-3 text-sm font-black">System Policies</h2>
          <div className="space-y-2 text-xs">
            {(policies || []).map((p) => (
              <div key={p.key} className="rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3">
                <div className="font-mono font-bold text-[#6b3df0]">{p.key}</div>
                <div className="mt-0.5 text-[var(--text-secondary)]">{p.description}</div>
                <div className="mt-1 font-semibold">{JSON.stringify(p.value_json)}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
          <h2 className="mb-3 text-sm font-black">Feature Flags</h2>
          <div className="space-y-2 text-xs">
            {(flags || []).map((f) => (
              <div key={f.key} className="flex items-center justify-between rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3">
                <div>
                  <div className="font-mono font-bold">{f.key}</div>
                  <div className="text-[var(--text-secondary)]">{f.description}</div>
                </div>
                <span className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold ${f.is_enabled ? "bg-emerald-500/15 text-emerald-600" : "bg-zinc-500/20 text-zinc-400"}`}>
                  {f.is_enabled ? "ENABLED" : "DISABLED"}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
