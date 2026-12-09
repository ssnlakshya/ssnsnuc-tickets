"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, FileSpreadsheet, Upload, XCircle } from "lucide-react";
import { ApiClientError, formatPaiseToInr } from "@ssnsnuc/api-client";
import { adminApi } from "@/lib/api";

interface FinanceSummary {
  total_payment_attempts: number;
  pending_verification: number;
  approved_payments: number;
  rejected_payments: number;
  overdue_verifications: number;
  gross_confirmed_paise: number;
  refunded_paise: number;
  net_confirmed_paise: number;
  imported_bank_transactions: number;
  unmatched_merchant_transactions: number;
  csv_import_batches: number;
}

interface MerchantTxn {
  id: string;
  transaction_date: string;
  direction: string;
  amount_paise: number;
  utr_raw?: string | null;
  normalized_utr?: string | null;
  remarks?: string | null;
  reconciliation_status: string;
}

interface CandidateRec {
  id: string;
  merchant_transaction_id: string;
  match_tier: string;
  confidence_score: number;
  match_reasons_json: string[];
  merchant_transaction: MerchantTxn;
}

interface QueueItem {
  attempt_id: string;
  attempt_reference: string;
  attempt_status: string;
  booking_id: string;
  booking_reference: string;
  booking_status: string;
  student_name: string;
  student_email: string;
  event_title: string;
  expected_amount_paise: number;
  callback_received: boolean;
  callback_status?: string | null;
  returned_utr_normalized?: string | null;
  is_overdue: boolean;
  candidates: CandidateRec[];
}

interface CsvPreview {
  batch_id: string;
  filename: string;
  total_rows: number;
  valid_rows: number;
  invalid_rows: number;
  duplicate_rows: number;
  detected_columns: string[];
}

interface RefundRow {
  id: string;
  booking_reference: string;
  refund_amount_paise: number;
  reason: string;
  status: string;
  refund_utr?: string | null;
}

export default function AdminFinancePage() {
  const qc = useQueryClient();
  const [tab, setTab] = useState<"QUEUE" | "CSV" | "REFUNDS">("QUEUE");
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<CsvPreview | null>(null);
  const [manualTxnByAttempt, setManualTxnByAttempt] = useState<Record<string, string>>({});
  const [rejectReasonByAttempt, setRejectReasonByAttempt] = useState<Record<string, string>>({});
  const [refundUtrById, setRefundUtrById] = useState<Record<string, string>>({});
  const [banner, setBanner] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const { data: summary } = useQuery<FinanceSummary>({
    queryKey: ["finance-summary"],
    queryFn: () => adminApi.get<FinanceSummary>("/api/v1/finance/summary"),
  });

  const { data: queue } = useQuery<QueueItem[]>({
    queryKey: ["finance-queue"],
    queryFn: () => adminApi.get<QueueItem[]>("/api/v1/finance/queue"),
  });

  const { data: txns } = useQuery<MerchantTxn[]>({
    queryKey: ["finance-txns"],
    queryFn: () => adminApi.get<MerchantTxn[]>("/api/v1/finance/transactions"),
  });

  const { data: refunds } = useQuery<RefundRow[]>({
    queryKey: ["finance-refunds"],
    queryFn: () => adminApi.get<RefundRow[]>("/api/v1/finance/refunds"),
  });

  const previewMutation = useMutation({
    mutationFn: async () => {
      if (!csvFile) throw new Error("Choose a CSV file first.");
      const fd = new FormData();
      fd.append("file", csvFile);
      return adminApi.post<CsvPreview>("/api/v1/finance/csv-imports/preview", fd);
    },
    onSuccess: (p) => {
      setPreview(p);
      setErr(null);
      setBanner(`Preview ready: ${p.valid_rows} valid, ${p.duplicate_rows} duplicate, ${p.invalid_rows} invalid rows.`);
    },
    onError: (e) => {
      setErr(e instanceof ApiClientError ? e.message : "CSV preview failed.");
    },
  });

  const confirmCsvMutation = useMutation({
    mutationFn: (batchId: string) =>
      adminApi.post<{ imported_count: number; matches_created: number }>(`/api/v1/finance/csv-imports/${batchId}/confirm`),
    onSuccess: (res) => {
      setPreview(null);
      setCsvFile(null);
      setBanner(`Imported ${res.imported_count} bank rows and generated ${res.matches_created} candidate match suggestions.`);
      qc.invalidateQueries({ queryKey: ["finance-summary"] });
      qc.invalidateQueries({ queryKey: ["finance-queue"] });
      qc.invalidateQueries({ queryKey: ["finance-txns"] });
    },
    onError: (e) => setErr(e instanceof ApiClientError ? e.message : "Import failed."),
  });

  const approveMutation = useMutation({
    mutationFn: ({ attemptId, txnId }: { attemptId: string; txnId: string }) =>
      adminApi.post<{ booking_reference: string; tickets_issued: number }>(
        `/api/v1/finance/verifications/${attemptId}/approve`,
        { merchant_transaction_id: txnId }
      ),
    onSuccess: (res) => {
      setBanner(`Approved ${res.booking_reference} and minted ${res.tickets_issued} QR pass(es).`);
      setErr(null);
      qc.invalidateQueries({ queryKey: ["finance-summary"] });
      qc.invalidateQueries({ queryKey: ["finance-queue"] });
      qc.invalidateQueries({ queryKey: ["finance-txns"] });
    },
    onError: (e) => setErr(e instanceof ApiClientError ? e.message : "Approval failed."),
  });

  const rejectMutation = useMutation({
    mutationFn: ({ attemptId, reason }: { attemptId: string; reason: string }) =>
      adminApi.post(`/api/v1/finance/verifications/${attemptId}/reject`, {
        reason,
        allow_resubmission: false,
      }),
    onSuccess: () => {
      setBanner("Payment rejected and inventory released.");
      setErr(null);
      qc.invalidateQueries({ queryKey: ["finance-summary"] });
      qc.invalidateQueries({ queryKey: ["finance-queue"] });
    },
    onError: (e) => setErr(e instanceof ApiClientError ? e.message : "Rejection failed."),
  });

  const completeRefundMutation = useMutation({
    mutationFn: ({ refundId, utr }: { refundId: string; utr: string }) =>
      adminApi.post(`/api/v1/finance/refunds/${refundId}/process`, { status: "COMPLETED", refund_utr: utr }),
    onSuccess: () => {
      setBanner("Manual refund marked COMPLETED and tickets revoked.");
      qc.invalidateQueries({ queryKey: ["finance-refunds"] });
      qc.invalidateQueries({ queryKey: ["finance-summary"] });
    },
    onError: (e) => setErr(e instanceof ApiClientError ? e.message : "Refund completion failed."),
  });

  const creditPool = (txns || []).filter(
    (t) => t.direction === "CREDIT" && (t.reconciliation_status === "UNMATCHED" || t.reconciliation_status === "SUGGESTED")
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight sm:text-2xl">Finance Reconciliation &amp; Approvals</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Upload merchant bank statement CSVs, inspect candidate matches, and explicitly approve or reject bookings.
          </p>
        </div>

        <div className="inline-flex rounded-full border border-[var(--border)] bg-[var(--surface)] p-1">
          {(["QUEUE", "CSV", "REFUNDS"] as const).map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setTab(t)}
              className={`rounded-full px-3.5 py-1.5 text-xs font-bold ${
                tab === t ? "bg-indigo-600 text-white" : "text-[var(--text-secondary)]"
              }`}
            >
              {t === "QUEUE" ? "Verification Queue" : t === "CSV" ? "Bank CSV Import" : "Refunds"}
            </button>
          ))}
        </div>
      </div>

      {/* KPI Strip */}
      {summary && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4">
            <div className="text-[11px] text-[var(--text-secondary)]">Pending Review</div>
            <div className="mt-1 text-xl font-black text-amber-400">{summary.pending_verification}</div>
          </div>
          <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4">
            <div className="text-[11px] text-[var(--text-secondary)]">Approved</div>
            <div className="mt-1 text-xl font-black text-emerald-400">{summary.approved_payments}</div>
          </div>
          <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4">
            <div className="text-[11px] text-[var(--text-secondary)]">Overdue (&gt;24h)</div>
            <div className="mt-1 text-xl font-black text-red-400">{summary.overdue_verifications}</div>
          </div>
          <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4">
            <div className="text-[11px] text-[var(--text-secondary)]">Net Collections</div>
            <div className="mt-1 text-lg font-black">{formatPaiseToInr(summary.net_confirmed_paise)}</div>
          </div>
          <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4">
            <div className="text-[11px] text-[var(--text-secondary)]">Unmatched Credits</div>
            <div className="mt-1 text-xl font-black text-indigo-400">{summary.unmatched_merchant_transactions}</div>
          </div>
          <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4">
            <div className="text-[11px] text-[var(--text-secondary)]">CSV Batches</div>
            <div className="mt-1 text-xl font-black">{summary.csv_import_batches}</div>
          </div>
        </div>
      )}

      {banner && <div className="rounded-2xl border border-emerald-500/30 bg-emerald-500/10 p-3.5 text-sm text-emerald-300">{banner}</div>}
      {err && <div className="rounded-2xl border border-red-500/30 bg-red-500/10 p-3.5 text-sm text-red-400">{err}</div>}

      {tab === "CSV" && (
        <div className="space-y-5 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5">
          <h2 className="flex items-center gap-2 font-bold">
            <FileSpreadsheet className="h-4 w-4 text-indigo-400" /> Upload Official Merchant Bank Statement CSV
          </h2>
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
            <input
              type="file"
              accept=".csv"
              onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
              className="text-sm"
            />
            <button
              type="button"
              disabled={!csvFile || previewMutation.isPending}
              onClick={() => previewMutation.mutate()}
              className="inline-flex min-h-[40px] items-center justify-center gap-2 rounded-full bg-indigo-600 px-5 py-2 text-xs font-bold text-white disabled:opacity-50"
            >
              <Upload className="h-3.5 w-3.5" />
              {previewMutation.isPending ? "Parsing CSV..." : "Preview CSV"}
            </button>
          </div>

          {preview && (
            <div className="space-y-3 rounded-2xl border border-indigo-500/30 bg-[var(--bg)] p-4 text-xs">
              <div className="font-bold">
                {preview.filename} — {preview.valid_rows} valid / {preview.duplicate_rows} duplicate / {preview.invalid_rows} invalid
              </div>
              <div className="text-[var(--text-secondary)]">Columns: {preview.detected_columns.join(", ")}</div>
              <button
                type="button"
                disabled={confirmCsvMutation.isPending}
                onClick={() => confirmCsvMutation.mutate(preview.batch_id)}
                className="rounded-full bg-emerald-600 px-5 py-2 text-xs font-bold text-white"
              >
                {confirmCsvMutation.isPending ? "Importing..." : "Confirm Import & Run Reconciliation"}
              </button>
            </div>
          )}
        </div>
      )}

      {tab === "QUEUE" && (
        <div className="space-y-4">
          {(queue || []).map((item) => {
            const bestCandidateId = item.candidates[0]?.merchant_transaction_id || "";
            const chosenTxnId = manualTxnByAttempt[item.attempt_id] ?? bestCandidateId;
            return (
              <div key={item.attempt_id} className="space-y-4 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-bold text-indigo-400">{item.booking_reference}</span>
                      <span className="rounded-full bg-amber-500/15 px-2.5 py-0.5 text-[10px] font-bold text-amber-300">
                        {item.booking_status}
                      </span>
                      {item.is_overdue && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-red-500/20 px-2.5 py-0.5 text-[10px] font-bold text-red-400">
                          <AlertTriangle className="h-3 w-3" /> OVERDUE
                        </span>
                      )}
                    </div>
                    <div className="mt-1 font-bold">
                      {item.student_name} ({item.student_email}) — {item.event_title}
                    </div>
                    <div className="mt-1 text-xs text-[var(--text-secondary)]">
                      Attempt: {item.attempt_reference} · Callback UTR: {item.returned_utr_normalized || "None provided"}
                    </div>
                  </div>
                  <div className="text-right text-lg font-black text-emerald-400">
                    {formatPaiseToInr(item.expected_amount_paise)}
                  </div>
                </div>

                {/* Candidate Matches */}
                {item.candidates.length > 0 && (
                  <div className="space-y-2 rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3 text-xs">
                    <div className="font-bold text-[var(--text-secondary)]">Reconciliation Suggestions (Requires Finance Confirmation)</div>
                    {item.candidates.map((c) => (
                      <div key={c.id} className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border)] pt-2">
                        <div>
                          <span className="mr-2 rounded bg-indigo-500/20 px-2 py-0.5 text-[10px] font-bold text-indigo-300">
                            {c.match_tier} ({c.confidence_score}%)
                          </span>
                          UTR: <strong>{c.merchant_transaction.normalized_utr || "N/A"}</strong> ·{" "}
                          {formatPaiseToInr(c.merchant_transaction.amount_paise)} · {c.match_reasons_json.join(" · ")}
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                {/* Manual Selector + Approve / Reject */}
                <div className="grid gap-3 sm:grid-cols-12">
                  <select
                    value={chosenTxnId}
                    onChange={(e) =>
                      setManualTxnByAttempt((prev) => ({ ...prev, [item.attempt_id]: e.target.value }))
                    }
                    className="min-h-[40px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs sm:col-span-5"
                  >
                    <option value="">Select Bank Credit Transaction...</option>
                    {creditPool.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.transaction_date} · {formatPaiseToInr(t.amount_paise)} · UTR: {t.normalized_utr || "NONE"} ({t.remarks || ""})
                      </option>
                    ))}
                  </select>

                  <button
                    type="button"
                    disabled={!chosenTxnId || approveMutation.isPending}
                    onClick={() => approveMutation.mutate({ attemptId: item.attempt_id, txnId: chosenTxnId })}
                    className="inline-flex min-h-[40px] items-center justify-center gap-1.5 rounded-full bg-emerald-600 px-4 py-2 text-xs font-bold text-white disabled:opacity-40 sm:col-span-3"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" /> Approve &amp; Mint QR
                  </button>

                  <div className="flex gap-2 sm:col-span-4">
                    <input
                      value={rejectReasonByAttempt[item.attempt_id] || ""}
                      onChange={(e) =>
                        setRejectReasonByAttempt((prev) => ({ ...prev, [item.attempt_id]: e.target.value }))
                      }
                      placeholder="Rejection reason"
                      className="min-h-[40px] flex-1 rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs"
                    />
                    <button
                      type="button"
                      disabled={!(rejectReasonByAttempt[item.attempt_id] || "").trim() || rejectMutation.isPending}
                      onClick={() =>
                        rejectMutation.mutate({
                          attemptId: item.attempt_id,
                          reason: rejectReasonByAttempt[item.attempt_id],
                        })
                      }
                      className="inline-flex min-h-[40px] items-center gap-1 rounded-full border border-red-500/40 px-3 text-xs font-bold text-red-400 disabled:opacity-40"
                    >
                      <XCircle className="h-3.5 w-3.5" /> Reject
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
          {queue?.length === 0 && (
            <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-8 text-center text-sm text-[var(--text-secondary)]">
              No pending paid bookings in the Finance verification queue.
            </div>
          )}
        </div>
      )}

      {tab === "REFUNDS" && (
        <div className="space-y-3">
          {(refunds || []).map((r) => (
            <div key={r.id} className="flex flex-col justify-between gap-3 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4 sm:flex-row sm:items-center">
              <div>
                <div className="font-mono text-xs font-bold text-indigo-400">{r.booking_reference}</div>
                <div className="font-bold">{formatPaiseToInr(r.refund_amount_paise)} — {r.status}</div>
                <div className="text-xs text-[var(--text-secondary)]">{r.reason}</div>
              </div>
              {r.status !== "COMPLETED" && r.status !== "REJECTED" && (
                <div className="flex gap-2">
                  <input
                    value={refundUtrById[r.id] || ""}
                    onChange={(e) => setRefundUtrById((prev) => ({ ...prev, [r.id]: e.target.value }))}
                    placeholder="Manual Refund UTR"
                    className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs"
                  />
                  <button
                    type="button"
                    disabled={!(refundUtrById[r.id] || "").trim()}
                    onClick={() => completeRefundMutation.mutate({ refundId: r.id, utr: refundUtrById[r.id] })}
                    className="rounded-full bg-emerald-600 px-4 py-2 text-xs font-bold text-white disabled:opacity-40"
                  >
                    Mark Completed
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
