"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CreditCard, History, Lock, Upload } from "lucide-react";
import { ApiClientError } from "@ssnsnuc/api-client";
import { api } from "@/lib/api";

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

export function MerchantConfigPanel() {
  const qc = useQueryClient();
  const [displayName, setDisplayName] = useState("");
  const [upiId, setUpiId] = useState("");
  const [instructions, setInstructions] = useState("");
  const [merchantQrUrl, setMerchantQrUrl] = useState("");
  const [uploadingQr, setUploadingQr] = useState(false);
  const [environment, setEnvironment] = useState<"DEVELOPMENT" | "PRODUCTION">("DEVELOPMENT");
  const [reauthPassword, setReauthPassword] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const { data: active } = useQuery<MerchantConfig>({
    queryKey: ["merchant-active"],
    queryFn: () => api.get<MerchantConfig>("/api/v1/payments/merchant"),
  });

  const { data: history } = useQuery<MerchantConfig[]>({
    queryKey: ["merchant-history"],
    queryFn: () => api.get<MerchantConfig[]>("/api/v1/payments/merchant/history"),
  });

  const updateMutation = useMutation({
    mutationFn: () =>
      api.request<MerchantConfig>("/api/v1/payments/merchant", {
        method: "PUT",
        headers: { "X-Reauth-Password": reauthPassword },
        body: JSON.stringify({
          merchant_display_name: displayName,
          merchant_upi_id: upiId,
          merchant_qr_url: merchantQrUrl || undefined,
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
        <h1 className="text-xl font-black tracking-tight sm:text-2xl">Centralized Merchant UPI Configuration</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          All paid events collect into this single official SSN Lakshya merchant account. Clubs cannot override payment destinations.
        </p>
      </div>

      {active && (
        <div className="rounded-3xl border border-[#6b3df0]/30 bg-[#f3effd] p-5 dark:bg-[#20193a]">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#6b3df0] dark:text-[#b49eff]">
              <CreditCard className="h-4 w-4" /> Active Configuration · Version {active.version}
            </span>
            <span className="rounded-full bg-amber-500/20 px-2.5 py-0.5 text-[11px] font-bold text-amber-700 dark:text-amber-300">
              {active.environment}
            </span>
          </div>
          <div className="mt-3 flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="text-lg font-black">{active.merchant_display_name}</div>
              <div className="font-mono text-sm font-bold text-emerald-700 dark:text-emerald-400">{active.merchant_upi_id}</div>
              {active.payment_instructions && (
                <p className="mt-2 text-xs text-[var(--text-secondary)]">{active.payment_instructions}</p>
              )}
            </div>
            {active.merchant_qr_url && (
              <div className="rounded-2xl bg-white p-2 shadow-sm">
                <img src={active.merchant_qr_url} alt="Active Merchant UPI QR" className="h-24 w-24 object-contain" />
              </div>
            )}
          </div>
        </div>
      )}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          updateMutation.mutate();
        }}
        className="space-y-4 rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm"
      >
        <h2 className="flex items-center gap-2 font-bold">
          <Lock className="h-4 w-4 text-amber-500" /> Rotate / Update Official Merchant Account
        </h2>
        {msg && <div className="rounded-xl bg-emerald-500/15 p-3 text-xs text-emerald-700 dark:text-emerald-300">{msg}</div>}
        {err && <div className="rounded-xl bg-red-500/15 p-3 text-xs text-red-600 dark:text-red-400">{err}</div>}
        <div className="grid gap-3 sm:grid-cols-3">
          <input
            required
            value={displayName}
            onChange={(e) => setDisplayName(e.target.value)}
            placeholder="Merchant Display Name"
            className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
          />
          <input
            required
            value={upiId}
            onChange={(e) => setUpiId(e.target.value)}
            placeholder="merchant@bank"
            className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
          />
          <select
            value={environment}
            onChange={(e) => setEnvironment(e.target.value as "DEVELOPMENT" | "PRODUCTION")}
            className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
          >
            <option value="DEVELOPMENT">DEVELOPMENT</option>
            <option value="PRODUCTION">PRODUCTION</option>
          </select>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <input
            value={instructions}
            onChange={(e) => setInstructions(e.target.value)}
            placeholder="Student payment instructions (optional)"
            className="min-h-[42px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
          />
          <label className="flex min-h-[42px] cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed border-[var(--border)] bg-[var(--bg)] px-3 text-xs font-semibold hover:border-[#6b3df0]">
            <Upload className="h-3.5 w-3.5 text-[#6b3df0]" />
            {uploadingQr ? "Uploading QR..." : merchantQrUrl ? "Official Merchant QR Uploaded" : "Upload Official Merchant QR Image (Optional)"}
            <input
              type="file"
              accept="image/*"
              className="hidden"
              onChange={async (e) => {
                const f = e.target.files?.[0];
                if (!f) return;
                setUploadingQr(true);
                try {
                  const fd = new FormData();
                  fd.append("file", f);
                  fd.append("folder", "merchant-qr");
                  const res = await api.post<{ url: string }>("/api/v1/uploads/image", fd);
                  setMerchantQrUrl(res.url);
                } catch (err) {
                  setErr(err instanceof ApiClientError ? err.message : "Failed to upload QR image.");
                } finally {
                  setUploadingQr(false);
                }
              }}
            />
          </label>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <input
            required
            type="password"
            value={reauthPassword}
            onChange={(e) => setReauthPassword(e.target.value)}
            placeholder="Re-enter your Super Admin password to authorize"
            className="min-h-[42px] rounded-xl border border-amber-500/40 bg-[var(--bg)] px-3 py-2 text-sm"
          />
          <button
            type="submit"
            disabled={updateMutation.isPending}
            className="min-h-[42px] rounded-full bg-[#6b3df0] px-5 py-2 text-xs font-bold text-white"
          >
            {updateMutation.isPending ? "Updating..." : "Save & Activate New Version"}
          </button>
        </div>
      </form>

      <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
        <h2 className="mb-3 flex items-center gap-2 text-sm font-bold">
          <History className="h-4 w-4 text-[#6b3df0]" /> Version Audit History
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
