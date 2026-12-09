"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CreditCard, History, Lock } from "lucide-react";
import { ApiClientError } from "@ssnsnuc/api-client";
import { adminApi } from "@/lib/api";

interface MerchantConfig {
  id: string;
  version: number;
  merchant_display_name: string;
  merchant_upi_id: string;
  merchant_qr_url?: string | null;
  payment_instructions?: string | null;
  environment: string;
  is_active: boolean;
  created_at: string;
}

export default function AdminMerchantPage() {
  const qc = useQueryClient();
  const [displayName, setDisplayName] = useState("");
  const [upiId, setUpiId] = useState("");
  const [instructions, setInstructions] = useState("");
  const [environment, setEnvironment] = useState<"DEVELOPMENT" | "PRODUCTION">("DEVELOPMENT");
  const [reauthPassword, setReauthPassword] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const { data: active } = useQuery<MerchantConfig>({
    queryKey: ["merchant-active"],
    queryFn: () => adminApi.get<MerchantConfig>("/api/v1/payments/merchant"),
  });

  const { data: history } = useQuery<MerchantConfig[]>({
    queryKey: ["merchant-history"],
    queryFn: () => adminApi.get<MerchantConfig[]>("/api/v1/payments/merchant/history"),
  });

  const updateMutation = useMutation({
    mutationFn: () =>
      adminApi.request<MerchantConfig>("/api/v1/payments/merchant", {
        method: "PUT",
        headers: { "X-Reauth-Password": reauthPassword },
        body: JSON.stringify({
          merchant_display_name: displayName,
          merchant_upi_id: upiId,
          payment_instructions: instructions || undefined,
          environment,
        }),
      }),
    onSuccess: (cfg) => {
      setMsg(`Activated Merchant Configuration v${cfg.version} (${cfg.merchant_upi_id}).`);
      setErr(null);
      setReauthPassword("");
      qc.invalidateQueries({ queryKey: ["merchant-active"] });
      qc.invalidateQueries({ queryKey: ["merchant-history"] });
    },
    onError: (e) => {
      setErr(e instanceof ApiClientError ? e.message : "Failed to update merchant config.");
      setMsg(null);
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold tracking-tight sm:text-2xl">Centralized Merchant UPI Configuration</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          All paid events collect into this single official SSN Lakshya merchant account. Clubs cannot override payment destinations.
        </p>
      </div>

      {active && (
        <div className="rounded-2xl border border-indigo-500/30 bg-indigo-500/10 p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-indigo-300">
              <CreditCard className="h-4 w-4" /> Active Configuration · Version {active.version}
            </span>
            <span className="rounded-full bg-amber-500/20 px-2.5 py-0.5 text-[11px] font-bold text-amber-300">
              {active.environment}
            </span>
          </div>
          <div className="mt-3 text-lg font-bold">{active.merchant_display_name}</div>
          <div className="font-mono text-sm text-emerald-400">{active.merchant_upi_id}</div>
          {active.payment_instructions && (
            <p className="mt-2 text-xs text-[var(--text-secondary)]">{active.payment_instructions}</p>
          )}
        </div>
      )}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          updateMutation.mutate();
        }}
        className="space-y-4 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5"
      >
        <h2 className="flex items-center gap-2 font-bold">
          <Lock className="h-4 w-4 text-amber-400" /> Rotate / Update Official Merchant Account
        </h2>
        {msg && <div className="rounded-xl bg-emerald-500/15 p-3 text-xs text-emerald-300">{msg}</div>}
        {err && <div className="rounded-xl bg-red-500/15 p-3 text-xs text-red-400">{err}</div>}
        <div className="grid gap-3 sm:grid-cols-3">
          <input
            required
            value={displayName}
            onChange={(e) => setDisplayName(e.target.value)}
            placeholder="Merchant Display Name"
            className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-base sm:text-sm"
          />
          <input
            required
            value={upiId}
            onChange={(e) => setUpiId(e.target.value)}
            placeholder="merchant@bank"
            className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-base sm:text-sm"
          />
          <select
            value={environment}
            onChange={(e) => setEnvironment(e.target.value as "DEVELOPMENT" | "PRODUCTION")}
            className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-base sm:text-sm"
          >
            <option value="DEVELOPMENT">DEVELOPMENT</option>
            <option value="PRODUCTION">PRODUCTION</option>
          </select>
        </div>
        <input
          value={instructions}
          onChange={(e) => setInstructions(e.target.value)}
          placeholder="Student payment instructions (optional)"
          className="min-h-[42px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-base sm:text-sm"
        />
        <div className="grid gap-3 sm:grid-cols-2">
          <input
            required
            type="password"
            value={reauthPassword}
            onChange={(e) => setReauthPassword(e.target.value)}
            placeholder="Re-enter your Super Admin password to authorize"
            className="min-h-[42px] rounded-xl border border-amber-500/40 bg-[var(--bg)] px-3 py-2 text-base sm:text-sm"
          />
          <button
            type="submit"
            disabled={updateMutation.isPending}
            className="min-h-[42px] rounded-full bg-indigo-600 px-5 py-2 text-xs font-bold text-white"
          >
            {updateMutation.isPending ? "Updating..." : "Save & Activate New Version"}
          </button>
        </div>
      </form>

      <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5">
        <h2 className="mb-3 flex items-center gap-2 text-sm font-bold">
          <History className="h-4 w-4 text-indigo-400" /> Version Audit History
        </h2>
        <div className="space-y-2 text-xs">
          {(history || []).map((h) => (
            <div key={h.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3">
              <div>
                <strong>v{h.version}</strong> · {h.merchant_display_name} ({h.merchant_upi_id})
              </div>
              <div className="text-[var(--text-secondary)]">
                {h.environment} · {h.is_active ? "ACTIVE" : "ARCHIVED"}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
