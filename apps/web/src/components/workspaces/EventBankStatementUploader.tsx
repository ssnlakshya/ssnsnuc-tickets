"use client";

import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, FileSpreadsheet, QrCode, RefreshCw, Upload, X } from "lucide-react";
import { ApiClientError, formatPaiseToInr } from "@ssnsnuc/api-client";
import { api } from "@/lib/api";
import { useAuth } from "@/components/providers";

export interface EventBankStatementResult {
  event_id: string;
  event_title: string;
  batch_id: string;
  filename: string;
  total_rows: number;
  valid_rows: number;
  duplicate_rows: number;
  invalid_rows: number;
  auto_confirmed_count: number;
  pending_manual_review_count: number;
  unmatched_credits_count: number;
  auto_confirmed: Array<{
    booking_id: string;
    booking_reference: string;
    student_name: string;
    student_email: string;
    utr: string;
    amount_paise: number;
    tickets_issued: number;
    ticket_references?: string[];
  }>;
  pending_manual_review: Array<{
    booking_id?: string | null;
    booking_reference?: string | null;
    attempt_id?: string | null;
    merchant_transaction_id?: string | null;
    student_name?: string | null;
    utr?: string | null;
    amount_paise: number;
    expected_amount_paise?: number;
    can_confirm_match?: boolean;
    reason: string;
  }>;
  unmatched_credits: Array<{
    merchant_transaction_id: string;
    amount_paise: number;
    utr?: string | null;
    reason: string;
  }>;
}

export function EventBankStatementUploader({
  eventId,
  eventTitle,
  onClose,
}: {
  eventId: string;
  eventTitle: string;
  onClose?: () => void;
}) {
  const qc = useQueryClient();
  const { user } = useAuth();
  const canApproveFinance = Boolean(user?.permissions?.includes("payment:approve") || user?.workspaces?.super_admin);

  const [file, setFile] = useState<File | null>(null);
  const [bankProfile, setBankProfile] = useState("GENERIC");
  const [submitting, setSubmitting] = useState(false);
  const [reconcilingExisting, setReconcilingExisting] = useState(false);
  const [confirmingKey, setConfirmingKey] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isDupCsvError, setIsDupCsvError] = useState(false);
  const [result, setResult] = useState<EventBankStatementResult | null>(null);

  const invalidateAll = () => {
    qc.invalidateQueries({ queryKey: ["manage-events"] });
    qc.invalidateQueries({ queryKey: ["event-registrations", eventId] });
    qc.invalidateQueries({ queryKey: ["event-manage-detail", eventId] });
    qc.invalidateQueries({ queryKey: ["ops-summary", eventId] });
    qc.invalidateQueries({ queryKey: ["my-passes"] });
    qc.invalidateQueries({ queryKey: ["my-bookings"] });
    qc.invalidateQueries({ queryKey: ["booking-payment-status"] });
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setSubmitting(true);
    setError(null);
    setIsDupCsvError(false);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("bank_profile", bankProfile);
      const res = await api.post<EventBankStatementResult>(
        `/api/v1/events/${eventId}/bank-statement`,
        fd
      );
      setResult(res);
      invalidateAll();
    } catch (err) {
      if (err instanceof ApiClientError) {
        setError(err.message);
        setIsDupCsvError(err.code === "DUPLICATE_CSV_FILE");
      } else {
        setError("Failed to process bank statement CSV.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleReconcileExisting = async () => {
    setReconcilingExisting(true);
    setError(null);
    setIsDupCsvError(false);
    try {
      const res = await api.post<EventBankStatementResult>(`/api/v1/events/${eventId}/reconcile-existing`);
      setResult(res);
      invalidateAll();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to re-match existing bank records.");
    } finally {
      setReconcilingExisting(false);
    }
  };

  const handleConfirmMatch = async (attemptId: string, merchantTxnId: string) => {
    setConfirmingKey(attemptId);
    setError(null);
    try {
      await api.post(`/api/v1/finance/reconciliation/approve`, {
        payment_attempt_id: attemptId,
        merchant_transaction_id: merchantTxnId,
        internal_notes: "Confirmed match from Event Bank Statement reconciliation view",
      });
      await handleReconcileExisting();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to confirm matched payment.");
    } finally {
      setConfirmingKey(null);
    }
  };

  return (
    <div className="space-y-4 rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2 text-sm font-black">
            <FileSpreadsheet className="h-4 w-4 text-[#6b3df0]" />
            Upload Bank Statement CSV — {eventTitle}
          </div>
          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            Automatically detects standard Indian bank columns (including <code>Deposits (Cr)</code>, <code>Withdrawals (Dr)</code>, and UPI UTRs inside <code>Description</code> like <code>UPI/123456789012/...</code>). Unique UTR + exact amount matches confirm bookings, mint Gate QR tickets, and unlock them on Student <strong>My Tickets</strong>.
          </p>
        </div>
        {onClose && (
          <button
            type="button"
            onClick={onClose}
            aria-label="Close bank statement panel"
            className="rounded-full p-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg)]"
          >
            <X className="h-4 w-4" />
          </button>
        )}
      </div>

      {error && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-red-500/30 bg-red-500/10 p-3 text-xs font-medium text-red-600 dark:text-red-400">
          <span>{error}</span>
          {isDupCsvError && (
            <button
              type="button"
              disabled={reconcilingExisting}
              onClick={() => void handleReconcileExisting()}
              className="inline-flex items-center gap-1.5 rounded-full bg-[#6b3df0] px-4 py-1.5 text-xs font-bold text-white hover:bg-[#5a2ee0]"
            >
              <RefreshCw className={`h-3 w-3 ${reconcilingExisting ? "animate-spin" : ""}`} />
              Re-Match Previously Imported Records
            </button>
          )}
        </div>
      )}

      <form onSubmit={handleUpload} className="flex flex-wrap items-center gap-3">
        <select
          value={bankProfile}
          onChange={(e) => setBankProfile(e.target.value)}
          className="min-h-[40px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 text-xs font-semibold"
        >
          <option value="GENERIC">Auto-detect CSV Columns</option>
          <option value="HDFC">HDFC Statement</option>
          <option value="ICICI">ICICI Statement</option>
          <option value="SBI">SBI Statement</option>
        </select>
        <input
          type="file"
          accept=".csv,text/csv"
          required
          onChange={(e) => setFile(e.target.files?.[0] || null)}
          className="text-xs file:mr-3 file:rounded-full file:border-0 file:bg-[#f3effd] file:px-4 file:py-2 file:text-xs file:font-bold file:text-[#6b3df0]"
        />
        <button
          type="submit"
          disabled={!file || submitting}
          className="inline-flex min-h-[40px] items-center gap-2 rounded-full bg-[#6b3df0] px-5 py-2 text-xs font-bold text-white disabled:opacity-50"
        >
          <Upload className="h-3.5 w-3.5" />
          {submitting ? "Reconciling..." : "Upload & Auto-Match UTRs"}
        </button>
        <button
          type="button"
          disabled={reconcilingExisting}
          onClick={() => void handleReconcileExisting()}
          className="inline-flex min-h-[40px] items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--bg)] px-4 py-2 text-xs font-bold hover:border-[#6b3df0] disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 text-[#6b3df0] ${reconcilingExisting ? "animate-spin" : ""}`} />
          Re-Match Imported Records
        </button>
      </form>

      {result && (
        <div className="space-y-4 border-t border-[var(--border)] pt-4">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="rounded-2xl bg-[var(--bg)] p-3 text-xs">
              <div className="text-[var(--text-secondary)]">CSV Rows</div>
              <div className="mt-0.5 text-lg font-black">
                {result.valid_rows}/{result.total_rows}
              </div>
              <div className="text-[10px] text-[var(--text-secondary)]">
                {result.duplicate_rows} dup · {result.invalid_rows} invalid
              </div>
            </div>
            <div className="rounded-2xl bg-emerald-500/10 p-3 text-xs text-emerald-700 dark:text-emerald-300">
              <div>Matched &amp; Confirmed</div>
              <div className="mt-0.5 text-lg font-black">{result.auto_confirmed_count}</div>
              <div className="text-[10px]">Gate QR tickets active</div>
            </div>
            <div className="rounded-2xl bg-amber-500/10 p-3 text-xs text-amber-700 dark:text-amber-300">
              <div>Pending Review</div>
              <div className="mt-0.5 text-lg font-black">{result.pending_manual_review_count}</div>
              <div className="text-[10px]">Mismatch / Duplicate</div>
            </div>
            <div className="rounded-2xl bg-[var(--bg)] p-3 text-xs">
              <div className="text-[var(--text-secondary)]">Unmatched Credits</div>
              <div className="mt-0.5 text-lg font-black">{result.unmatched_credits_count}</div>
              <div className="text-[10px] text-[var(--text-secondary)]">No matching open UTR</div>
            </div>
          </div>

          {result.auto_confirmed.length > 0 && (
            <div className="space-y-2">
              <div className="flex items-center gap-1.5 text-xs font-bold text-emerald-600 dark:text-emerald-400">
                <CheckCircle2 className="h-4 w-4" /> Confirmed Tickets &amp; Active Gate QR Passes
              </div>
              <div className="max-h-52 space-y-1.5 overflow-y-auto text-xs">
                {result.auto_confirmed.map((c) => (
                  <div
                    key={c.booking_id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-500/25 bg-emerald-500/10 px-3.5 py-2.5"
                  >
                    <div>
                      <div>
                        <strong className="font-mono text-emerald-700 dark:text-emerald-300">{c.booking_reference}</strong>{" "}
                        · <strong>{c.student_name}</strong> ({c.student_email})
                      </div>
                      {c.ticket_references && c.ticket_references.length > 0 && (
                        <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[11px] font-mono text-emerald-700 dark:text-emerald-300">
                          <QrCode className="h-3 w-3" />
                          Gate QR Active: {c.ticket_references.join(", ")}
                        </div>
                      )}
                    </div>
                    <span className="font-mono font-bold">
                      UTR {c.utr} · {formatPaiseToInr(c.amount_paise)} · {c.tickets_issued} ticket(s)
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {result.pending_manual_review.length > 0 && (
            <div className="space-y-1.5">
              <div className="flex items-center gap-1.5 text-xs font-bold text-amber-600 dark:text-amber-400">
                <AlertTriangle className="h-3.5 w-3.5" /> Kept Pending Manual Review
              </div>
              <div className="max-h-48 space-y-1.5 overflow-y-auto text-xs">
                {result.pending_manual_review.map((p, idx) => (
                  <div
                    key={idx}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-500/25 bg-amber-500/5 px-3 py-2"
                  >
                    <div>
                      <span>
                        {p.booking_reference ? <strong className="font-mono">{p.booking_reference}</strong> : "CSV Row"}{" "}
                        {p.student_name ? `· ${p.student_name}` : ""} · UTR{" "}
                        <span className="font-mono">{p.utr || "—"}</span> · {formatPaiseToInr(p.amount_paise)}
                      </span>
                      <div className="text-[11px] font-semibold text-amber-700 dark:text-amber-300">{p.reason}</div>
                    </div>
                    {canApproveFinance && p.can_confirm_match && p.attempt_id && p.merchant_transaction_id && (
                      <button
                        type="button"
                        disabled={confirmingKey === p.attempt_id}
                        onClick={() => void handleConfirmMatch(p.attempt_id!, p.merchant_transaction_id!)}
                        className="rounded-full bg-emerald-600 px-3.5 py-1.5 text-[11px] font-bold text-white hover:bg-emerald-700 disabled:opacity-50"
                      >
                        {confirmingKey === p.attempt_id ? "Confirming..." : "Confirm Match & Generate Gate QR"}
                      </button>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
