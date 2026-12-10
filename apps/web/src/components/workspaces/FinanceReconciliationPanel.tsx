"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  Eye,
  FileSpreadsheet,
  PauseCircle,
  Search,
  ShieldCheck,
  Upload,
  X,
  XCircle,
} from "lucide-react";
import { ApiClientError, formatPaiseToInr } from "@ssnsnuc/api-client";
import { api } from "@/lib/api";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { MetricStripSkeleton, TableRowSkeleton } from "@/components/ui/Skeletons";
import { useToast } from "@/components/ui/ToastProvider";

interface FinanceSummary {
  total_payment_attempts: number;
  pending_verification: number;
  pending_amount_paise: number;
  approved_payments: number;
  rejected_payments: number;
  on_hold_payments: number;
  duplicate_utr_alerts: number;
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
  source?: string;
  verification_evidence_ref?: string | null;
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
  organization_name: string;
  ticket_quantity: number;
  expected_amount_paise: number;
  callback_received: boolean;
  callback_status?: string | null;
  returned_utr_normalized?: string | null;
  submitted_utr_raw?: string | null;
  submitted_utr_normalized?: string | null;
  acknowledged_by_student: boolean;
  is_late_payment: boolean;
  duplicate_utr_flagged: boolean;
  hold_reason?: string | null;
  utr_submission_count: number;
  submitted_at?: string | null;
  created_at: string;
  is_overdue: boolean;
  candidates: CandidateRec[];
}

interface PaginatedPaymentsResponse {
  items: QueueItem[];
  total: number;
  page: number;
  page_size: number;
}

interface PaymentDetail extends QueueItem {
  items: Array<{ ticket_type_name: string; quantity: number; subtotal_paise: number }>;
  verifications: Array<{
    id: string;
    decision: string;
    verification_source: string;
    rejection_reason?: string | null;
    internal_notes?: string | null;
    decided_at: string;
  }>;
  duplicate_bookings: Array<{ booking_reference: string; booking_status: string }>;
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

const REJECT_REASONS = [
  "Transaction not found",
  "Incorrect UTR",
  "Incorrect amount",
  "Duplicate transaction",
  "Payment sent to incorrect merchant",
  "Transaction failed or reversed",
  "Other",
];

function safeCsvCell(value: string | number | null | undefined): string {
  const s = String(value ?? "").replace(/"/g, '""');
  const prefixed = s && ["=", "+", "-", "@", "\t", "\r"].includes(s[0]) ? `'${s}` : s;
  return `"${prefixed}"`;
}

export function FinanceReconciliationPanel({ defaultTab = "QUEUE" }: { defaultTab?: "QUEUE" | "CSV" | "REFUNDS" }) {
  const qc = useQueryClient();
  const { pushToast } = useToast();
  const [tab, setTab] = useState<"QUEUE" | "CSV" | "REFUNDS">(defaultTab);

  // Filters & pagination for Payment Verification Table
  const [searchQ, setSearchQ] = useState("");
  const [statusFilter, setStatusFilter] = useState("PENDING_VERIFICATION");
  const [duplicateOnly, setDuplicateOnly] = useState(false);
  const [overdueOnly, setOverdueOnly] = useState(false);
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [sortOrder, setSortOrder] = useState<"oldest_pending" | "newest">("oldest_pending");
  const [page, setPage] = useState(1);

  // Batch selection & drawer state
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [batchConfirmOpen, setBatchConfirmOpen] = useState(false);
  const [activeAttemptId, setActiveAttemptId] = useState<string | null>(null);

  // Review drawer action forms
  const [manualUtr, setManualUtr] = useState("");
  const [manualAmountRupees, setManualAmountRupees] = useState("");
  const [manualEvidenceRef, setManualEvidenceRef] = useState("");
  const [manualNotes, setManualNotes] = useState("");
  const [manualBankChecked, setManualBankChecked] = useState(false);
  const [selectedCsvTxnId, setSelectedCsvTxnId] = useState("");

  const [rejectReasonPreset, setRejectReasonPreset] = useState(REJECT_REASONS[0]);
  const [rejectReasonCustom, setRejectReasonCustom] = useState("");
  const [rejectAllowResubmit, setRejectAllowResubmit] = useState(false);

  const [holdReason, setHoldReason] = useState("");
  const [holdAllowCorrection, setHoldAllowCorrection] = useState(true);

  // CSV + Refund state
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<CsvPreview | null>(null);
  const [refundUtrById, setRefundUtrById] = useState<Record<string, string>>({});
  const [err, setErr] = useState<string | null>(null);

  const { data: summary, isLoading: loadingSummary } = useQuery<FinanceSummary>({
    queryKey: ["finance-summary", dateFrom, dateTo],
    queryFn: () => {
      const qs = new URLSearchParams();
      if (dateFrom) qs.set("date_from", dateFrom);
      if (dateTo) qs.set("date_to", dateTo);
      const qStr = qs.toString();
      return api.get<FinanceSummary>(`/api/v1/super-admin/payments/summary${qStr ? `?${qStr}` : ""}`);
    },
  });

  const listParams = new URLSearchParams();
  if (searchQ.trim()) listParams.set("q", searchQ.trim());
  if (statusFilter) listParams.set("status", statusFilter);
  if (duplicateOnly) listParams.set("duplicate_only", "true");
  if (overdueOnly) listParams.set("overdue_only", "true");
  if (dateFrom) listParams.set("date_from", dateFrom);
  if (dateTo) listParams.set("date_to", dateTo);
  listParams.set("sort", sortOrder);
  listParams.set("page", String(page));
  listParams.set("page_size", "20");

  const { data: pagedPayments, isLoading: loadingPayments } = useQuery<PaginatedPaymentsResponse>({
    queryKey: ["super-admin-payments", listParams.toString()],
    queryFn: () => api.get<PaginatedPaymentsResponse>(`/api/v1/super-admin/payments?${listParams.toString()}`),
  });

  const { data: activeDetail, isLoading: loadingDetail } = useQuery<PaymentDetail>({
    queryKey: ["super-admin-payment-detail", activeAttemptId],
    queryFn: () => api.get<PaymentDetail>(`/api/v1/super-admin/payments/${activeAttemptId}`),
    enabled: Boolean(activeAttemptId),
  });

  const { data: txns } = useQuery<MerchantTxn[]>({
    queryKey: ["finance-txns"],
    queryFn: () => api.get<MerchantTxn[]>("/api/v1/finance/transactions"),
  });

  const { data: refunds } = useQuery<RefundRow[]>({
    queryKey: ["finance-refunds"],
    queryFn: () => api.get<RefundRow[]>("/api/v1/finance/refunds"),
  });

  const refreshAll = () => {
    qc.invalidateQueries({ queryKey: ["finance-summary"] });
    qc.invalidateQueries({ queryKey: ["super-admin-payments"] });
    qc.invalidateQueries({ queryKey: ["super-admin-payment-detail"] });
    qc.invalidateQueries({ queryKey: ["finance-txns"] });
  };

  const openReviewDrawer = (item: QueueItem) => {
    setActiveAttemptId(item.attempt_id);
    setManualUtr(item.submitted_utr_normalized || item.returned_utr_normalized || "");
    setManualAmountRupees((item.expected_amount_paise / 100).toFixed(2));
    setManualEvidenceRef("");
    setManualNotes("");
    setManualBankChecked(false);
    setSelectedCsvTxnId(item.candidates[0]?.merchant_transaction_id || "");
    setHoldReason("");
    setRejectReasonCustom("");
    setErr(null);
  };

  const approveCsvMutation = useMutation({
    mutationFn: ({ attemptId, txnId, notes }: { attemptId: string; txnId: string; notes?: string }) =>
      api.post<{ booking_reference: string; tickets_issued: number }>(
        `/api/v1/super-admin/payments/${attemptId}/approve`,
        { merchant_transaction_id: txnId, internal_notes: notes || undefined }
      ),
    onSuccess: (res) => {
      pushToast({ title: `Approved ${res.booking_reference}`, description: `Activated ${res.tickets_issued} ticket(s).`, tone: "success" });
      setErr(null);
      setActiveAttemptId(null);
      refreshAll();
    },
    onError: (e) => setErr(e instanceof ApiClientError ? e.message : "CSV-backed approval failed."),
  });

  const approveManualMutation = useMutation({
    mutationFn: () => {
      if (!activeAttemptId) throw new Error("No payment selected");
      const parsedPaise = Math.round(Number(manualAmountRupees) * 100);
      return api.post<{ booking_reference: string; tickets_issued: number }>(
        `/api/v1/super-admin/payments/${activeAttemptId}/approve`,
        {
          confirmed_bank_utr: manualUtr.trim(),
          confirmed_amount_paise: parsedPaise,
          verification_evidence_ref: manualEvidenceRef.trim() || undefined,
          confirm_bank_record_checked: manualBankChecked,
          internal_notes: manualNotes.trim() || undefined,
        }
      );
    },
    onSuccess: (res) => {
      pushToast({ title: `Verified ${res.booking_reference}`, description: `Manual approval minted ${res.tickets_issued} ticket(s).`, tone: "success" });
      setErr(null);
      setActiveAttemptId(null);
      refreshAll();
    },
    onError: (e) => setErr(e instanceof ApiClientError ? e.message : "Manual verification failed."),
  });

  const holdMutation = useMutation({
    mutationFn: () => {
      if (!activeAttemptId) throw new Error("No payment selected");
      return api.post(`/api/v1/super-admin/payments/${activeAttemptId}/hold`, {
        reason: holdReason.trim(),
        allow_utr_correction: holdAllowCorrection,
        internal_notes: manualNotes.trim() || undefined,
      });
    },
    onSuccess: () => {
      pushToast({ title: "Payment placed on hold", tone: "info" });
      setErr(null);
      setActiveAttemptId(null);
      refreshAll();
    },
    onError: (e) => setErr(e instanceof ApiClientError ? e.message : "Could not place on hold."),
  });

  const rejectMutation = useMutation({
    mutationFn: () => {
      if (!activeAttemptId) throw new Error("No payment selected");
      const reason = rejectReasonPreset === "Other" ? rejectReasonCustom.trim() : rejectReasonPreset;
      return api.post(`/api/v1/super-admin/payments/${activeAttemptId}/reject`, {
        reason,
        allow_resubmission: rejectAllowResubmit,
        internal_notes: manualNotes.trim() || undefined,
      });
    },
    onSuccess: () => {
      pushToast({ title: "Payment rejected", tone: "info" });
      setErr(null);
      setActiveAttemptId(null);
      refreshAll();
    },
    onError: (e) => setErr(e instanceof ApiClientError ? e.message : "Rejection failed."),
  });

  const batchApproveMutation = useMutation({
    mutationFn: (items: Array<{ attempt_id: string; merchant_transaction_id: string }>) =>
      api.post<{ approved_count: number; failed_count: number }>(
        "/api/v1/super-admin/payments/batch-approve",
        { items }
      ),
    onSuccess: (res) => {
      pushToast({
        title: `Batch complete: ${res.approved_count} approved`,
        description: res.failed_count ? `${res.failed_count} item(s) could not be verified.` : undefined,
        tone: res.failed_count ? "info" : "success",
      });
      setSelectedIds([]);
      setBatchConfirmOpen(false);
      refreshAll();
    },
    onError: (e) => setErr(e instanceof ApiClientError ? e.message : "Batch approval failed."),
  });

  const previewMutation = useMutation({
    mutationFn: async () => {
      if (!csvFile) throw new Error("Choose a CSV file first.");
      const fd = new FormData();
      fd.append("file", csvFile);
      return api.post<CsvPreview>("/api/v1/finance/csv-imports/preview", fd);
    },
    onSuccess: (p) => {
      setPreview(p);
      setErr(null);
      pushToast({
        title: "CSV preview ready",
        description: `${p.valid_rows} valid · ${p.duplicate_rows} duplicate · ${p.invalid_rows} invalid`,
        tone: "info",
      });
    },
    onError: (e) => setErr(e instanceof ApiClientError ? e.message : "CSV preview failed."),
  });

  const confirmCsvMutation = useMutation({
    mutationFn: (batchId: string) =>
      api.post<{ imported_count: number; matches_created: number }>(`/api/v1/finance/csv-imports/${batchId}/confirm`),
    onSuccess: (res) => {
      setPreview(null);
      setCsvFile(null);
      pushToast({
        title: `Imported ${res.imported_count} bank rows`,
        description: `Generated ${res.matches_created} candidate matches.`,
        tone: "success",
      });
      refreshAll();
    },
    onError: (e) => setErr(e instanceof ApiClientError ? e.message : "CSV import failed."),
  });

  const completeRefundMutation = useMutation({
    mutationFn: ({ refundId, utr }: { refundId: string; utr: string }) =>
      api.post(`/api/v1/finance/refunds/${refundId}/process`, { status: "COMPLETED", refund_utr: utr }),
    onSuccess: () => {
      pushToast({ title: "Manual refund completed", tone: "success" });
      qc.invalidateQueries({ queryKey: ["finance-refunds"] });
      refreshAll();
    },
    onError: (e) => setErr(e instanceof ApiClientError ? e.message : "Refund completion failed."),
  });

  const creditPool = (txns || []).filter(
    (t) => t.direction === "CREDIT" && (t.reconciliation_status === "UNMATCHED" || t.reconciliation_status === "SUGGESTED")
  );
  const rows = pagedPayments?.items || [];
  const totalPages = pagedPayments ? Math.max(1, Math.ceil(pagedPayments.total / pagedPayments.page_size)) : 1;

  // Batch items eligible (CSV candidate with exact amount match)
  const batchEligibleItems = rows
    .filter((r) => selectedIds.includes(r.attempt_id) && r.booking_status !== "CONFIRMED" && r.candidates.length > 0)
    .map((r) => ({
      row: r,
      attempt_id: r.attempt_id,
      merchant_transaction_id: r.candidates[0].merchant_transaction_id,
    }));
  const batchTotalPaise = batchEligibleItems.reduce((acc, item) => acc + item.row.expected_amount_paise, 0);
  const batchTicketCount = batchEligibleItems.reduce((acc, item) => acc + (item.row.ticket_quantity || 1), 0);

  const exportCsv = () => {
    const header = ["Booking Ref", "Student", "Email", "Event", "Club", "Qty", "Amount (INR)", "Submitted UTR", "Booking Status", "Attempt Status", "Submitted At"];
    const lines = [header.join(",")];
    for (const r of rows) {
      lines.push(
        [
          safeCsvCell(r.booking_reference),
          safeCsvCell(r.student_name),
          safeCsvCell(r.student_email),
          safeCsvCell(r.event_title),
          safeCsvCell(r.organization_name),
          safeCsvCell(r.ticket_quantity),
          safeCsvCell((r.expected_amount_paise / 100).toFixed(2)),
          safeCsvCell(r.submitted_utr_normalized || r.returned_utr_normalized || ""),
          safeCsvCell(r.booking_status),
          safeCsvCell(r.attempt_status),
          safeCsvCell(r.submitted_at || ""),
        ].join(",")
      );
    }
    const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `upi-verification-queue-page-${page}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-black tracking-tight sm:text-2xl">Centralized UPI Payment Verification</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Verify student UTR submissions manually against bank statements or imported CSVs before unlocking admission tickets.
          </p>
        </div>

        <div className="inline-flex rounded-full border border-[var(--border)] bg-[var(--surface)] p-1">
          {(["QUEUE", "CSV", "REFUNDS"] as const).map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setTab(t)}
              className={`ui-btn rounded-full px-4 py-1.5 text-xs font-bold ${
                tab === t ? "bg-[var(--accent)] text-white" : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              }`}
            >
              {t === "QUEUE" ? "Payments Queue" : t === "CSV" ? "Bank CSV Import" : "Refunds"}
            </button>
          ))}
        </div>
      </div>

      {/* KPI Summary Strip */}
      {loadingSummary ? (
        <MetricStripSkeleton count={6} />
      ) : summary ? (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          <div className="ui-card rounded-2xl p-4">
            <div className="text-[11px] font-semibold text-[var(--text-secondary)]">Pending Verification</div>
            <div className="mt-1 text-xl font-black text-amber-500">{summary.pending_verification}</div>
            <div className="text-[11px] font-semibold text-[var(--text-secondary)]">
              {formatPaiseToInr(summary.pending_amount_paise)} unverified
            </div>
          </div>
          <div className="ui-card rounded-2xl p-4">
            <div className="text-[11px] font-semibold text-[var(--text-secondary)]">Verified Payments</div>
            <div className="mt-1 text-xl font-black text-emerald-500">{summary.approved_payments}</div>
            <div className="text-[11px] font-semibold text-emerald-600 dark:text-emerald-400">
              {formatPaiseToInr(summary.net_confirmed_paise)} net
            </div>
          </div>
          <div className="ui-card rounded-2xl p-4">
            <div className="text-[11px] font-semibold text-[var(--text-secondary)]">On Hold</div>
            <div className="mt-1 text-xl font-black text-[var(--accent)]">{summary.on_hold_payments}</div>
            <div className="text-[11px] text-[var(--text-secondary)]">Needs attention</div>
          </div>
          <div className="ui-card rounded-2xl p-4">
            <div className="text-[11px] font-semibold text-[var(--text-secondary)]">Duplicate UTR Alerts</div>
            <div className="mt-1 text-xl font-black text-red-500">{summary.duplicate_utr_alerts}</div>
            <div className="text-[11px] text-[var(--text-secondary)]">Flagged conflicts</div>
          </div>
          <div className="ui-card rounded-2xl p-4">
            <div className="text-[11px] font-semibold text-[var(--text-secondary)]">Overdue (&gt;24h)</div>
            <div className="mt-1 text-xl font-black text-red-500">{summary.overdue_verifications}</div>
            <div className="text-[11px] text-[var(--text-secondary)]">{summary.rejected_payments} rejected total</div>
          </div>
          <div className="ui-card rounded-2xl p-4">
            <div className="text-[11px] font-semibold text-[var(--text-secondary)]">Unmatched Bank Txns</div>
            <div className="mt-1 text-xl font-black">{summary.unmatched_merchant_transactions}</div>
            <div className="text-[11px] text-[var(--text-secondary)]">{summary.csv_import_batches} CSV batches</div>
          </div>
        </div>
      ) : null}

      {err && (
        <div className="rounded-2xl border border-red-500/30 bg-red-500/10 p-3.5 text-sm text-red-600 dark:text-red-400">
          {err}
        </div>
      )}

      {/* TAB 1: Paginated Payments Table */}
      {tab === "QUEUE" && (
        <div className="space-y-4">
          {/* Search & Filters */}
          <div className="ui-card grid gap-3 rounded-2xl p-4 sm:grid-cols-2 lg:grid-cols-12">
            <div className="relative lg:col-span-4">
              <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[var(--text-secondary)]" />
              <input
                value={searchQ}
                onChange={(e) => {
                  setSearchQ(e.target.value);
                  setPage(1);
                }}
                placeholder="Search UTR, booking ref, student email..."
                className="min-h-[40px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] py-2 pl-9 pr-3 text-xs outline-none focus:border-[var(--accent)]"
              />
            </div>

            <select
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setPage(1);
              }}
              className="min-h-[40px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 text-xs lg:col-span-2"
            >
              <option value="">All Statuses</option>
              <option value="PENDING_VERIFICATION">Pending Verification</option>
              <option value="ON_HOLD">On Hold</option>
              <option value="CONFIRMED">Verified / Confirmed</option>
              <option value="REJECTED">Rejected</option>
              <option value="PENDING_PAYMENT">Awaiting UPI Payment</option>
              <option value="EXPIRED">Expired / Late</option>
            </select>

            <input
              type="date"
              aria-label="Submitted from date (IST)"
              value={dateFrom}
              onChange={(e) => {
                setDateFrom(e.target.value);
                setPage(1);
              }}
              className="min-h-[40px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 text-xs lg:col-span-2"
            />
            <input
              type="date"
              aria-label="Submitted to date (IST)"
              value={dateTo}
              onChange={(e) => {
                setDateTo(e.target.value);
                setPage(1);
              }}
              className="min-h-[40px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 text-xs lg:col-span-2"
            />

            <select
              value={sortOrder}
              onChange={(e) => setSortOrder(e.target.value as "oldest_pending" | "newest")}
              className="min-h-[40px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 text-xs lg:col-span-2"
            >
              <option value="oldest_pending">Oldest Pending First</option>
              <option value="newest">Newest First</option>
            </select>

            <div className="flex flex-wrap items-center justify-between gap-3 sm:col-span-2 lg:col-span-12">
              <div className="flex flex-wrap items-center gap-4 text-xs font-semibold">
                <label className="inline-flex cursor-pointer items-center gap-2">
                  <input
                    type="checkbox"
                    checked={duplicateOnly}
                    onChange={(e) => {
                      setDuplicateOnly(e.target.checked);
                      setPage(1);
                    }}
                    className="accent-[#6b3df0]"
                  />
                  Duplicate UTR flagged only
                </label>
                <label className="inline-flex cursor-pointer items-center gap-2">
                  <input
                    type="checkbox"
                    checked={overdueOnly}
                    onChange={(e) => {
                      setOverdueOnly(e.target.checked);
                      setPage(1);
                    }}
                    className="accent-[#6b3df0]"
                  />
                  Overdue (&gt;24h) only
                </label>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {batchEligibleItems.length > 0 && (
                  <button
                    type="button"
                    onClick={() => setBatchConfirmOpen(true)}
                    className="ui-btn inline-flex min-h-[36px] items-center gap-1.5 rounded-full bg-emerald-600 px-4 py-1.5 text-xs font-bold text-white"
                  >
                    <ShieldCheck className="h-3.5 w-3.5" />
                    Batch Approve ({batchEligibleItems.length} Matched)
                  </button>
                )}
                <button
                  type="button"
                  onClick={exportCsv}
                  disabled={!rows.length}
                  className="ui-btn inline-flex min-h-[36px] items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--surface)] px-4 py-1.5 text-xs font-bold disabled:opacity-40"
                >
                  <Download className="h-3.5 w-3.5" /> Export Page CSV
                </button>
              </div>
            </div>
          </div>

          {/* Operational Data Table */}
          <div className="ui-card overflow-hidden rounded-2xl">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[920px] text-left text-xs">
                <thead className="border-b border-[var(--border)] bg-[var(--bg)] text-[11px] font-bold uppercase tracking-wider text-[var(--text-secondary)]">
                  <tr>
                    <th className="px-4 py-3">Sel</th>
                    <th className="px-4 py-3">Booking · Event</th>
                    <th className="px-4 py-3">Student</th>
                    <th className="px-4 py-3">Qty · Amount</th>
                    <th className="px-4 py-3">Submitted UTR</th>
                    <th className="px-4 py-3">Bank Match / Status</th>
                    <th className="px-4 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {loadingPayments ? (
                    <>
                      <TableRowSkeleton cols={7} />
                      <TableRowSkeleton cols={7} />
                      <TableRowSkeleton cols={7} />
                    </>
                  ) : rows.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="px-4 py-10 text-center text-sm text-[var(--text-secondary)]">
                        No payment records match the selected filters.
                      </td>
                    </tr>
                  ) : (
                    rows.map((item) => {
                      const utr = item.submitted_utr_normalized || item.returned_utr_normalized;
                      const bestMatch = item.candidates[0];
                      const canBatch = Boolean(bestMatch && item.booking_status !== "CONFIRMED");
                      return (
                        <tr key={item.attempt_id} className="hover:bg-[var(--bg)]/60">
                          <td className="px-4 py-3.5">
                            <input
                              type="checkbox"
                              disabled={!canBatch}
                              aria-label={`Select ${item.booking_reference} for batch approve`}
                              checked={selectedIds.includes(item.attempt_id)}
                              onChange={(e) => {
                                setSelectedIds((prev) =>
                                  e.target.checked
                                    ? [...prev, item.attempt_id]
                                    : prev.filter((id) => id !== item.attempt_id)
                                );
                              }}
                              className="accent-[#6b3df0] disabled:opacity-30"
                            />
                          </td>
                          <td className="px-4 py-3.5">
                            <div className="font-mono font-bold text-[var(--accent)]">{item.booking_reference}</div>
                            <div className="font-semibold text-[var(--text-primary)]">{item.event_title}</div>
                            <div className="text-[11px] text-[var(--text-secondary)]">{item.organization_name}</div>
                          </td>
                          <td className="px-4 py-3.5">
                            <div className="font-semibold">{item.student_name}</div>
                            <div className="text-[11px] text-[var(--text-secondary)]">{item.student_email}</div>
                          </td>
                          <td className="px-4 py-3.5">
                            <div className="font-black text-[var(--text-primary)]">
                              {formatPaiseToInr(item.expected_amount_paise)}
                            </div>
                            <div className="text-[11px] text-[var(--text-secondary)]">{item.ticket_quantity} pass(es)</div>
                          </td>
                          <td className="px-4 py-3.5">
                            <div className="font-mono font-bold">{utr || "—"}</div>
                            <div className="text-[11px] text-[var(--text-secondary)]">
                              {item.submitted_at
                                ? new Date(item.submitted_at).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" })
                                : "Not submitted"}
                            </div>
                            {item.duplicate_utr_flagged && (
                              <span className="mt-1 inline-flex items-center gap-1 rounded bg-red-500/15 px-1.5 py-0.5 text-[10px] font-bold text-red-500">
                                <AlertTriangle className="h-3 w-3" /> Duplicate UTR
                              </span>
                            )}
                          </td>
                          <td className="px-4 py-3.5">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <StatusBadge
                                status={
                                  item.attempt_status === "ON_HOLD"
                                    ? "ON_HOLD"
                                    : item.attempt_status === "RESUBMISSION_REQUIRED"
                                      ? "RESUBMISSION_REQUIRED"
                                      : item.booking_status
                                }
                              />
                              {item.is_overdue && (
                                <span className="rounded-full bg-red-500/15 px-2 py-0.5 text-[10px] font-bold text-red-500">
                                  Overdue
                                </span>
                              )}
                              {item.is_late_payment && (
                                <span className="rounded-full bg-amber-500/15 px-2 py-0.5 text-[10px] font-bold text-amber-600 dark:text-amber-300">
                                  Late Pay
                                </span>
                              )}
                            </div>
                            {bestMatch ? (
                              <div className="mt-1 text-[11px] font-semibold text-emerald-600 dark:text-emerald-400">
                                CSV {bestMatch.match_tier} ({bestMatch.confidence_score}%)
                              </div>
                            ) : null}
                          </td>
                          <td className="px-4 py-3.5 text-right">
                            <button
                              type="button"
                              onClick={() => openReviewDrawer(item)}
                              className="ui-btn inline-flex min-h-[34px] items-center gap-1.5 rounded-full bg-[var(--accent-tint)] px-3.5 py-1.5 text-xs font-bold text-[var(--accent)] hover:bg-[var(--accent)] hover:text-white"
                            >
                              <Eye className="h-3.5 w-3.5" /> Review
                            </button>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>

            {pagedPayments && pagedPayments.total > 0 && (
              <div className="flex items-center justify-between border-t border-[var(--border)] px-4 py-3 text-xs text-[var(--text-secondary)]">
                <span>
                  Showing page {pagedPayments.page} of {totalPages} ({pagedPayments.total} total)
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={page <= 1}
                    onClick={() => setPage((p) => p - 1)}
                    className="rounded-full border border-[var(--border)] px-3 py-1 font-semibold disabled:opacity-40"
                  >
                    Prev
                  </button>
                  <button
                    type="button"
                    disabled={page >= totalPages}
                    onClick={() => setPage((p) => p + 1)}
                    className="rounded-full border border-[var(--border)] px-3 py-1 font-semibold disabled:opacity-40"
                  >
                    Next
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 2: CSV Reconciliation */}
      {tab === "CSV" && (
        <div className="ui-card space-y-5 rounded-3xl p-5">
          <h2 className="flex items-center gap-2 font-bold">
            <FileSpreadsheet className="h-4 w-4 text-[var(--accent)]" /> Upload Optional Bank Statement CSV
          </h2>
          <p className="text-xs text-[var(--text-secondary)]">
            CSV import parses bank credits and suggests UTR/amount matches cleanly. CSV import never activates tickets automatically — explicit Super Admin approval is still required.
          </p>
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
            <input type="file" accept=".csv" onChange={(e) => setCsvFile(e.target.files?.[0] || null)} className="text-sm" />
            <button
              type="button"
              disabled={!csvFile || previewMutation.isPending}
              onClick={() => previewMutation.mutate()}
              className="ui-btn inline-flex min-h-[40px] items-center justify-center gap-2 rounded-full bg-[var(--accent)] px-5 py-2 text-xs font-bold text-white disabled:opacity-50"
            >
              <Upload className="h-3.5 w-3.5" />
              {previewMutation.isPending ? "Parsing CSV..." : "Preview CSV"}
            </button>
          </div>

          {preview && (
            <div className="space-y-3 rounded-2xl border border-[var(--accent)]/30 bg-[var(--bg)] p-4 text-xs">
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
                {confirmCsvMutation.isPending ? "Importing..." : "Confirm Import & Match"}
              </button>
            </div>
          )}
        </div>
      )}

      {/* TAB 3: Refunds */}
      {tab === "REFUNDS" && (
        <div className="space-y-3">
          {!refunds?.length ? (
            <div className="ui-card rounded-3xl p-8 text-center text-sm text-[var(--text-secondary)]">
              No manual refund requests found.
            </div>
          ) : (
            refunds.map((r) => (
              <div key={r.id} className="ui-card flex flex-col justify-between gap-3 rounded-2xl p-4 sm:flex-row sm:items-center">
                <div>
                  <div className="font-mono text-xs font-bold text-[var(--accent)]">{r.booking_reference}</div>
                  <div className="font-bold">
                    {formatPaiseToInr(r.refund_amount_paise)} — {r.status}
                  </div>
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
                      disabled={!(refundUtrById[r.id] || "").trim() || completeRefundMutation.isPending}
                      onClick={() => completeRefundMutation.mutate({ refundId: r.id, utr: refundUtrById[r.id] })}
                      className="rounded-full bg-emerald-600 px-4 py-2 text-xs font-bold text-white disabled:opacity-40"
                    >
                      Mark Completed
                    </button>
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      )}

      {/* Batch Confirmation Modal */}
      {batchConfirmOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
          <div className="ui-card w-full max-w-md space-y-4 rounded-3xl p-6">
            <h2 className="text-lg font-black">Confirm Batch Approval</h2>
            <p className="text-xs text-[var(--text-secondary)]">
              Every selected booking will be revalidated server-side against its matched CREDIT merchant transaction before activating QR passes.
            </p>
            <div className="grid grid-cols-3 gap-3 rounded-2xl border border-[var(--border)] bg-[var(--bg)] p-3 text-center">
              <div>
                <div className="text-[10px] uppercase text-[var(--text-secondary)]">Payments</div>
                <div className="text-base font-black">{batchEligibleItems.length}</div>
              </div>
              <div>
                <div className="text-[10px] uppercase text-[var(--text-secondary)]">Total Verified</div>
                <div className="text-base font-black text-emerald-500">{formatPaiseToInr(batchTotalPaise)}</div>
              </div>
              <div>
                <div className="text-[10px] uppercase text-[var(--text-secondary)]">Tickets</div>
                <div className="text-base font-black">{batchTicketCount}</div>
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setBatchConfirmOpen(false)}
                className="rounded-full border border-[var(--border)] px-4 py-2 text-xs font-bold"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={batchApproveMutation.isPending}
                onClick={() =>
                  batchApproveMutation.mutate(
                    batchEligibleItems.map((i) => ({
                      attempt_id: i.attempt_id,
                      merchant_transaction_id: i.merchant_transaction_id,
                    }))
                  )
                }
                className="rounded-full bg-emerald-600 px-5 py-2 text-xs font-bold text-white disabled:opacity-50"
              >
                {batchApproveMutation.isPending ? "Approving..." : "Confirm Batch Approval"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Payment Review Drawer */}
      {activeAttemptId && (
        <div
          className="fixed inset-0 z-50 flex justify-end bg-black/60 backdrop-blur-sm"
          onClick={() => setActiveAttemptId(null)}
        >
          <div
            className="h-full w-full max-w-2xl overflow-y-auto border-l border-[var(--border)] bg-[var(--surface)] p-6 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-3 border-b border-[var(--border)] pb-4">
              <div>
                <div className="text-xs font-bold uppercase tracking-wider text-[var(--accent)]">
                  Payment Verification Review
                </div>
                <h2 className="mt-0.5 text-xl font-black">
                  {activeDetail?.booking_reference || "Loading..."}
                </h2>
              </div>
              <button
                type="button"
                aria-label="Close review drawer"
                onClick={() => setActiveAttemptId(null)}
                className="rounded-full p-2 hover:bg-[var(--bg)]"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {loadingDetail || !activeDetail ? (
              <div className="mt-6 h-64 animate-pulse rounded-2xl bg-[var(--bg)]" />
            ) : (
              <div className="mt-5 space-y-6 text-xs">
                {err && (
                  <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-red-600 dark:text-red-400">
                    {err}
                  </div>
                )}

                {/* Booking + Student Details */}
                <div className="grid gap-3 rounded-2xl border border-[var(--border)] bg-[var(--bg)] p-4 sm:grid-cols-2">
                  <div>
                    <div className="text-[10px] font-bold uppercase text-[var(--text-secondary)]">Student</div>
                    <div className="font-bold">{activeDetail.student_name}</div>
                    <div className="text-[var(--text-secondary)]">{activeDetail.student_email}</div>
                  </div>
                  <div>
                    <div className="text-[10px] font-bold uppercase text-[var(--text-secondary)]">Event &amp; Amount</div>
                    <div className="font-bold">{activeDetail.event_title}</div>
                    <div className="font-black text-emerald-500">
                      {formatPaiseToInr(activeDetail.expected_amount_paise)} ({activeDetail.ticket_quantity} pass)
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] font-bold uppercase text-[var(--text-secondary)]">Submitted UTR</div>
                    <div className="font-mono text-sm font-black">
                      {activeDetail.submitted_utr_normalized || activeDetail.returned_utr_normalized || "None"}
                    </div>
                    <div className="text-[var(--text-secondary)]">
                      Submissions: {activeDetail.utr_submission_count} · Acknowledged:{" "}
                      {activeDetail.acknowledged_by_student ? "Yes" : "No"}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] font-bold uppercase text-[var(--text-secondary)]">Current State</div>
                    <div className="mt-1">
                      <StatusBadge status={activeDetail.booking_status} />
                    </div>
                  </div>
                </div>

                {/* Duplicate UTR Alert */}
                {activeDetail.duplicate_bookings.length > 0 && (
                  <div className="rounded-2xl border border-red-500/40 bg-red-500/10 p-4 text-red-600 dark:text-red-300">
                    <div className="flex items-center gap-1.5 font-bold">
                      <AlertTriangle className="h-4 w-4" /> Duplicate UTR Warning
                    </div>
                    <p className="mt-1">
                      This UTR also appears on other booking(s):{" "}
                      {activeDetail.duplicate_bookings.map((d) => `${d.booking_reference} (${d.booking_status})`).join(", ")}
                    </p>
                  </div>
                )}

                {activeDetail.booking_status !== "CONFIRMED" && (
                  <>
                    {/* Path A: Approve via CSV Match */}
                    <div className="space-y-3 rounded-2xl border border-[var(--border)] p-4">
                      <h3 className="font-bold text-[var(--text-primary)]">Option A — Approve Using Imported Bank CSV Transaction</h3>
                      <select
                        value={selectedCsvTxnId}
                        onChange={(e) => setSelectedCsvTxnId(e.target.value)}
                        className="min-h-[40px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs"
                      >
                        <option value="">Select Bank Credit Transaction...</option>
                        {creditPool.map((t) => (
                          <option key={t.id} value={t.id}>
                            {t.transaction_date} · {formatPaiseToInr(t.amount_paise)} · UTR: {t.normalized_utr || "NONE"} ({t.source || "CSV"})
                          </option>
                        ))}
                      </select>
                      <button
                        type="button"
                        disabled={!selectedCsvTxnId || approveCsvMutation.isPending}
                        onClick={() =>
                          approveCsvMutation.mutate({
                            attemptId: activeDetail.attempt_id,
                            txnId: selectedCsvTxnId,
                            notes: manualNotes,
                          })
                        }
                        className="ui-btn inline-flex min-h-[40px] items-center gap-1.5 rounded-full bg-emerald-600 px-5 py-2 text-xs font-bold text-white disabled:opacity-40"
                      >
                        <CheckCircle2 className="h-4 w-4" />
                        {approveCsvMutation.isPending ? "Approving..." : "Approve via CSV Match"}
                      </button>
                    </div>

                    {/* Path B: Manual Approval Without CSV */}
                    <div className="space-y-3 rounded-2xl border border-[var(--accent)]/35 bg-[var(--accent-tint)]/35 p-4">
                      <h3 className="font-bold text-[var(--text-primary)]">
                        Option B — Manual Bank Verification (Without CSV Upload)
                      </h3>
                      <div className="grid gap-3 sm:grid-cols-2">
                        <div>
                          <label className="mb-1 block font-semibold">Confirmed Bank UTR *</label>
                          <input
                            value={manualUtr}
                            onChange={(e) => setManualUtr(e.target.value)}
                            className="min-h-[38px] w-full rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 font-mono text-xs font-bold uppercase"
                          />
                        </div>
                        <div>
                          <label className="mb-1 block font-semibold">Confirmed Received Amount (INR) *</label>
                          <input
                            type="number"
                            step="0.01"
                            value={manualAmountRupees}
                            onChange={(e) => setManualAmountRupees(e.target.value)}
                            className="min-h-[38px] w-full rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 font-bold"
                          />
                        </div>
                      </div>
                      <div className="grid gap-3 sm:grid-cols-2">
                        <input
                          value={manualEvidenceRef}
                          onChange={(e) => setManualEvidenceRef(e.target.value)}
                          placeholder="Evidence ref (e.g. SBI EOD Sheet #14)"
                          className="min-h-[38px] w-full rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5"
                        />
                        <input
                          value={manualNotes}
                          onChange={(e) => setManualNotes(e.target.value)}
                          placeholder="Internal reviewer notes (optional)"
                          className="min-h-[38px] w-full rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5"
                        />
                      </div>
                      <label className="flex cursor-pointer items-center gap-2 font-semibold">
                        <input
                          type="checkbox"
                          checked={manualBankChecked}
                          onChange={(e) => setManualBankChecked(e.target.checked)}
                          className="accent-[#6b3df0]"
                        />
                        I confirm this credit transaction matches official SSN Lakshya bank records.
                      </label>
                      <button
                        type="button"
                        disabled={!manualBankChecked || !manualUtr.trim() || approveManualMutation.isPending}
                        onClick={() => approveManualMutation.mutate()}
                        className="ui-btn inline-flex min-h-[40px] items-center gap-1.5 rounded-full bg-[var(--accent)] px-5 py-2 text-xs font-bold text-white disabled:opacity-40"
                      >
                        <ShieldCheck className="h-4 w-4" />
                        {approveManualMutation.isPending ? "Verifying..." : "Verify Bank Credit & Activate Ticket"}
                      </button>
                    </div>

                    {/* Hold & Reject Controls */}
                    <div className="grid gap-4 sm:grid-cols-2">
                      <div className="space-y-2 rounded-2xl border border-amber-500/35 p-4">
                        <h3 className="flex items-center gap-1.5 font-bold text-amber-600 dark:text-amber-400">
                          <PauseCircle className="h-4 w-4" /> Place On Hold
                        </h3>
                        <input
                          value={holdReason}
                          onChange={(e) => setHoldReason(e.target.value)}
                          placeholder="e.g. Pending bank settlement check"
                          className="min-h-[38px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-1.5"
                        />
                        <label className="flex items-center gap-2">
                          <input
                            type="checkbox"
                            checked={holdAllowCorrection}
                            onChange={(e) => setHoldAllowCorrection(e.target.checked)}
                            className="accent-amber-500"
                          />
                          Allow student to submit corrected UTR
                        </label>
                        <button
                          type="button"
                          disabled={holdReason.trim().length < 3 || holdMutation.isPending}
                          onClick={() => holdMutation.mutate()}
                          className="rounded-full border border-amber-500/40 px-4 py-1.5 font-bold text-amber-600 disabled:opacity-40 dark:text-amber-300"
                        >
                          Place On Hold
                        </button>
                      </div>

                      <div className="space-y-2 rounded-2xl border border-red-500/35 p-4">
                        <h3 className="flex items-center gap-1.5 font-bold text-red-500">
                          <XCircle className="h-4 w-4" /> Reject Submission
                        </h3>
                        <select
                          value={rejectReasonPreset}
                          onChange={(e) => setRejectReasonPreset(e.target.value)}
                          className="min-h-[38px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-1.5"
                        >
                          {REJECT_REASONS.map((r) => (
                            <option key={r} value={r}>
                              {r}
                            </option>
                          ))}
                        </select>
                        {rejectReasonPreset === "Other" && (
                          <input
                            value={rejectReasonCustom}
                            onChange={(e) => setRejectReasonCustom(e.target.value)}
                            placeholder="Custom rejection reason..."
                            className="min-h-[38px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-1.5"
                          />
                        )}
                        <label className="flex items-center gap-2">
                          <input
                            type="checkbox"
                            checked={rejectAllowResubmit}
                            onChange={(e) => setRejectAllowResubmit(e.target.checked)}
                            className="accent-red-500"
                          />
                          Keep reservation &amp; allow resubmit
                        </label>
                        <button
                          type="button"
                          disabled={(rejectReasonPreset === "Other" && rejectReasonCustom.trim().length < 3) || rejectMutation.isPending}
                          onClick={() => rejectMutation.mutate()}
                          className="rounded-full bg-red-600 px-4 py-1.5 font-bold text-white disabled:opacity-40"
                        >
                          Confirm Reject
                        </button>
                      </div>
                    </div>
                  </>
                )}

                {/* Decision Audit History */}
                {activeDetail.verifications.length > 0 && (
                  <div className="space-y-2 rounded-2xl border border-[var(--border)] bg-[var(--bg)] p-4">
                    <h3 className="font-bold">Verification History</h3>
                    {activeDetail.verifications.map((v) => (
                      <div key={v.id} className="border-t border-[var(--border)] pt-2">
                        <div className="flex items-center justify-between">
                          <span className="font-bold">{v.decision} ({v.verification_source})</span>
                          <span className="text-[var(--text-secondary)]">
                            {new Date(v.decided_at).toLocaleString("en-IN")}
                          </span>
                        </div>
                        {v.rejection_reason ? <div>Reason: {v.rejection_reason}</div> : null}
                        {v.internal_notes ? <div className="text-[var(--text-secondary)]">Notes: {v.internal_notes}</div> : null}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
