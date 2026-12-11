"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { QRCodeSVG } from "qrcode.react";
import {
  Activity,
  ArrowLeft,
  Check,
  Download,
  FileSpreadsheet,
  Plus,
  QrCode,
  Save,
  ShieldCheck,
  Upload,
  Users,
} from "lucide-react";
import { ApiClientError, formatPaiseToInr } from "@ssnsnuc/api-client";
import type { EventDetail, ExploreResponse } from "@ssnsnuc/shared-types";
import { api, API_BASE } from "@/lib/api";
import { useAuth } from "@/components/providers";
import { OperationsSummaryPanel } from "@/components/workspaces/OperationsSummaryPanel";
import { QrScannerPanel } from "@/components/workspaces/QrScannerPanel";
import { EventBankStatementUploader } from "@/components/workspaces/EventBankStatementUploader";
import { StatusBadge } from "@/components/ui/StatusBadge";

type EventTab = "overview" | "registrations" | "operations" | "scanner";

interface RegistrationRow {
  booking_id: string;
  booking_reference: string;
  booking_type: string;
  booking_status: string;
  total_amount_paise: number;
  ticket_quantity: number;
  tier_names: string;
  attendee_name: string;
  attendee_email: string;
  institution?: string;
  is_team_booking: boolean;
  team_name?: string | null;
  payment_attempt_status?: string | null;
  submitted_utr?: string | null;
  ticket_references: string[];
  checked_in: boolean;
  created_at: string;
}

interface RegistrationsPayload {
  event_id: string;
  event_title: string;
  summary: {
    total_registrations: number;
    confirmed: number;
    pending_verification: number;
    pending_payment: number;
    cancelled: number;
    checked_in: number;
    confirmed_revenue_paise: number;
  };
  items: RegistrationRow[];
}

interface CsvVerifyResult {
  filename: string;
  summary: {
    total_rows: number;
    matched_confirmed: number;
    matched_pending_verification: number;
    matched_other: number;
    unmatched: number;
  };
  rows: Array<{
    row_number: number;
    verification_status: string;
    match_reason: string;
    booking_reference?: string | null;
    booking_status?: string | null;
    attendee_name?: string | null;
    attendee_email?: string | null;
    ticket_reference?: string | null;
    submitted_utr?: string | null;
  }>;
}

interface MerchantConfigInfo {
  merchant_display_name: string;
  merchant_upi_id: string;
  merchant_qr_url?: string | null;
  payment_instructions?: string | null;
  version: number;
}

function EventManageDetailInner({
  eventId,
  backHref,
  backLabel,
}: {
  eventId: string;
  backHref: string;
  backLabel: string;
}) {
  const searchParams = useSearchParams();
  const initialTabParam = searchParams.get("tab");
  const initialTab: EventTab =
    initialTabParam === "registrations" ||
    initialTabParam === "operations" ||
    initialTabParam === "scanner"
      ? initialTabParam
      : "overview";

  const [selectedTab, setTab] = useState<EventTab | null>(null);
  const tab = selectedTab ?? initialTab;
  const { user } = useAuth();
  const qc = useQueryClient();
  const isSuperAdmin = Boolean(user?.workspaces?.super_admin);

  const [regSearch, setRegSearch] = useState("");
  const [regStatus, setRegStatus] = useState("");
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [csvResult, setCsvResult] = useState<CsvVerifyResult | null>(null);

  // Event Edit State (derived defaults avoid synchronous setState inside effects)
  const [titleDraft, setTitle] = useState<string | null>(null);
  const [shortDescDraft, setShortDesc] = useState<string | null>(null);
  const [descriptionDraft, setDescription] = useState<string | null>(null);
  const [eligibilityPolicyDraft, setEligibilityPolicy] = useState<string | null>(null);
  const [posterUrlDraft, setPosterUrl] = useState<string | null>(null);
  const [uploadingPoster, setUploadingPoster] = useState(false);
  const [paymentQrUrlDraft, setPaymentQrUrl] = useState<string | null>(null);
  const [uploadingQr, setUploadingQr] = useState(false);
  const [paymentUpiIdDraft, setPaymentUpiId] = useState<string | null>(null);
  const [paymentInstructionsDraft, setPaymentInstructions] = useState<string | null>(null);

  // Add Ticket Tier State
  const [tierName, setTierName] = useState("");
  const [tierPriceInr, setTierPriceInr] = useState("0");
  const [tierCap, setTierCap] = useState("50");

  const [notice, setNotice] = useState<string | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  const { data: eventDetail, isLoading } = useQuery<EventDetail>({
    queryKey: ["event-manage-detail", eventId],
    queryFn: () => api.get<EventDetail>(`/api/v1/events/${eventId}/manage-detail`),
  });

  const title = titleDraft ?? (eventDetail?.title || "");
  const shortDesc = shortDescDraft ?? (eventDetail?.short_description || "");
  const description = descriptionDraft ?? (eventDetail?.description || "");
  const eligibilityPolicy = eligibilityPolicyDraft ?? (eventDetail?.eligibility_policy || "SSN_SNUC");
  const posterUrl = posterUrlDraft ?? (eventDetail?.poster_url || "");
  const paymentQrUrl = paymentQrUrlDraft ?? (eventDetail?.payment_qr_url || "");
  const paymentUpiId = paymentUpiIdDraft ?? (eventDetail?.payment_upi_id || "");
  const paymentInstructions = paymentInstructionsDraft ?? (eventDetail?.payment_instructions || "");

  const { data: registrations, isLoading: loadingRegs } = useQuery<RegistrationsPayload>({
    queryKey: ["event-registrations", eventId, regStatus, regSearch],
    queryFn: () => {
      const sp = new URLSearchParams();
      if (regStatus) sp.set("status", regStatus);
      if (regSearch.trim()) sp.set("q", regSearch.trim());
      const qs = sp.toString();
      return api.get<RegistrationsPayload>(
        `/api/v1/events/${eventId}/registrations${qs ? `?${qs}` : ""}`
      );
    },
    enabled: tab === "registrations" || tab === "overview",
  });

  const { data: merchant } = useQuery<MerchantConfigInfo>({
    queryKey: ["active-merchant-readonly"],
    queryFn: () => api.get<MerchantConfigInfo>("/api/v1/payments/merchant"),
    enabled: Boolean(eventDetail && !eventDetail.is_free),
  });

  const { data: exploreMeta } = useQuery<ExploreResponse>({
    queryKey: ["explore-meta-detail"],
    queryFn: () => api.get<ExploreResponse>("/api/v1/events/explore"),
  });

  const updateEventMutation = useMutation({
    mutationFn: () =>
      api.patch<EventDetail>(`/api/v1/events/${eventId}`, {
        title: title.trim() || undefined,
        short_description: shortDesc.trim() || undefined,
        description: description.trim() || undefined,
        eligibility_policy: eligibilityPolicy,
        poster_url: posterUrl.trim() || undefined,
        payment_qr_url: paymentQrUrl.trim() || undefined,
        payment_upi_id: paymentUpiId.trim() || undefined,
        payment_instructions: paymentInstructions.trim() || undefined,
      }),
    onSuccess: () => {
      setNotice("Event details updated.");
      setErrMsg(null);
      qc.invalidateQueries({ queryKey: ["event-manage-detail", eventId] });
      qc.invalidateQueries({ queryKey: ["manage-events"] });
    },
    onError: (e) => {
      setErrMsg(e instanceof ApiClientError ? e.message : "Could not update event.");
      setNotice(null);
    },
  });

  const addTierMutation = useMutation({
    mutationFn: () =>
      api.post(`/api/v1/events/${eventId}/ticket-types`, {
        name: tierName.trim(),
        price_paise: Math.round(Number(tierPriceInr || "0") * 100),
        total_capacity: Number(tierCap || "50"),
      }),
    onSuccess: () => {
      setTierName("");
      setTierPriceInr("0");
      setTierCap("50");
      setNotice("Ticket category added.");
      setErrMsg(null);
      qc.invalidateQueries({ queryKey: ["event-manage-detail", eventId] });
    },
    onError: (e) => {
      setErrMsg(e instanceof ApiClientError ? e.message : "Could not add ticket category.");
      setNotice(null);
    },
  });

  const publishMutation = useMutation({
    mutationFn: () => api.post(`/api/v1/events/${eventId}/publish`),
    onSuccess: () => {
      setNotice("Event published directly and is now live for students.");
      setErrMsg(null);
      qc.invalidateQueries({ queryKey: ["event-manage-detail", eventId] });
      qc.invalidateQueries({ queryKey: ["manage-events"] });
    },
    onError: (e) => setErrMsg(e instanceof ApiClientError ? e.message : "Publish failed."),
  });

  const handlePosterUpload = async (file: File) => {
    setUploadingPoster(true);
    setErrMsg(null);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("folder", "posters");
      const res = await api.post<{ url: string }>("/api/v1/uploads/image", fd);
      setPosterUrl(res.url);
      setNotice("Poster uploaded. Click Save Event Details to persist.");
    } catch (e) {
      setErrMsg(e instanceof ApiClientError ? e.message : "Poster upload failed.");
    } finally {
      setUploadingPoster(false);
    }
  };

  const handlePaymentQrUpload = async (file: File) => {
    setUploadingQr(true);
    setErrMsg(null);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("folder", "event-qr");
      const res = await api.post<{ url: string }>("/api/v1/uploads/image", fd);
      setPaymentQrUrl(res.url);
      setNotice("Event Payment QR Code uploaded. Click Save Event Details to activate.");
    } catch (e) {
      setErrMsg(e instanceof ApiClientError ? e.message : "Payment QR upload failed.");
    } finally {
      setUploadingQr(false);
    }
  };

  const handleCsvVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!csvFile) return;
    setErrMsg(null);
    try {
      const fd = new FormData();
      fd.append("file", csvFile);
      const res = await api.post<CsvVerifyResult>(
        `/api/v1/events/${eventId}/registrations/verify-csv`,
        fd
      );
      setCsvResult(res);
      setNotice(
        `Verified CSV "${res.filename}": ${res.summary.matched_confirmed} confirmed, ${res.summary.matched_pending_verification} pending Finance, ${res.summary.unmatched} unmatched.`
      );
    } catch (err) {
      setErrMsg(err instanceof ApiClientError ? err.message : "CSV verification failed.");
    }
  };

  const handleExportCsv = async () => {
    const res = await fetch(`${API_BASE}/api/v1/operations/events/${eventId}/export.csv`, {
      credentials: "include",
    });
    if (!res.ok) return;
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `event-${eventId}-attendees.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (isLoading) {
    return <div className="h-64 animate-pulse rounded-3xl bg-[var(--surface)]" />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link href={backHref} className="inline-flex items-center gap-1.5 text-xs font-bold text-[#6b3df0] hover:underline">
          <ArrowLeft className="h-3.5 w-3.5" /> {backLabel}
        </Link>
        {eventDetail && (
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge status={eventDetail.status} />
            {(eventDetail.status === "DRAFT" ||
              eventDetail.status === "CHANGES_REQUESTED" ||
              eventDetail.status === "PENDING_APPROVAL") && (
              <button
                type="button"
                onClick={() => publishMutation.mutate()}
                disabled={publishMutation.isPending}
                className="inline-flex items-center gap-1.5 rounded-full bg-emerald-600 px-4 py-1.5 text-xs font-bold text-white"
              >
                <Check className="h-3.5 w-3.5" /> Publish Event
              </button>
            )}
          </div>
        )}
      </div>

      {eventDetail && (
        <div>
          <div className="text-xs font-bold uppercase tracking-wider text-[#6b3df0]">
            {eventDetail.organization_name}
          </div>
          <h1 className="mt-1 text-2xl font-black tracking-tight sm:text-3xl">{eventDetail.title}</h1>
          <p className="text-xs text-[var(--text-secondary)]">
            {new Date(eventDetail.start_at).toLocaleString("en-IN")} · {eventDetail.venue_name || "Campus Venue"}
          </p>
        </div>
      )}

      {/* Responsibility Tabs inside Event Management */}
      <div className="flex flex-wrap gap-1.5 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-1.5">
        {[
          { id: "overview" as const, label: "Details & Ticket Tiers", icon: Save },
          { id: "registrations" as const, label: "Registrations & CSV Verify", icon: Users },
          { id: "operations" as const, label: "Live Attendance", icon: Activity },
          { id: "scanner" as const, label: "Verify Entry (QR Scanner)", icon: QrCode },
        ].map((item) => {
          const Icon = item.icon;
          const active = tab === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => setTab(item.id)}
              className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-bold transition ${
                active
                  ? "bg-[#6b3df0] text-white shadow-sm"
                  : "text-[var(--text-secondary)] hover:bg-[var(--bg)] hover:text-[var(--text-primary)]"
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {item.label}
            </button>
          );
        })}
      </div>

      {notice && (
        <div className="rounded-2xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs font-medium text-emerald-700 dark:text-emerald-300">
          {notice}
        </div>
      )}
      {errMsg && (
        <div className="rounded-2xl border border-red-500/30 bg-red-500/10 p-3 text-xs font-medium text-red-600 dark:text-red-400">
          {errMsg}
        </div>
      )}

      {/* TAB 1: Event Edit + Ticket Categories */}
      {tab === "overview" && eventDetail && (
        <div className="grid gap-6 lg:grid-cols-12">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              updateEventMutation.mutate();
            }}
            className="space-y-4 rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm lg:col-span-7"
          >
            <h2 className="text-base font-black">Edit Event Information &amp; Poster</h2>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">Event Title</label>
                <input
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="min-h-[42px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">Eligibility Policy</label>
                <select
                  value={eligibilityPolicy}
                  onChange={(e) => setEligibilityPolicy(e.target.value)}
                  className="min-h-[42px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
                >
                  <option value="SSN_SNUC">SSN &amp; SNUC Students</option>
                  <option value="SSN_ONLY">SSN Students Only</option>
                  <option value="SNUC_ONLY">SNUC Students Only</option>
                  <option value="ALL_INCLUDING_EXTERNAL">Open to External Attendees</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">Event Poster Upload</label>
                <label className="flex min-h-[42px] cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed border-[var(--border)] bg-[var(--bg)] px-3 text-xs font-semibold hover:border-[#6b3df0]">
                  <Upload className="h-3.5 w-3.5 text-[#6b3df0]" />
                  {uploadingPoster ? "Uploading..." : posterUrl ? "Replace Poster Image" : "Upload Poster Image"}
                  <input
                    type="file"
                    accept="image/*"
                    className="hidden"
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      if (f) void handlePosterUpload(f);
                    }}
                  />
                </label>
              </div>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">Short Summary</label>
              <input
                value={shortDesc}
                onChange={(e) => setShortDesc(e.target.value)}
                className="min-h-[42px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">Detailed Description</label>
              <textarea
                rows={4}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3 text-sm"
              />
            </div>
            <div className="space-y-3 rounded-2xl border border-[var(--border)] bg-[var(--bg)] p-4">
              <div className="flex items-center gap-2 text-xs font-bold text-[#6b3df0]">
                <QrCode className="h-4 w-4" /> Event-Specific Payment QR &amp; UPI Instructions
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <label className="flex min-h-[42px] cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed border-[var(--border)] bg-[var(--surface)] px-3 text-xs font-semibold hover:border-[#6b3df0]">
                  <Upload className="h-3.5 w-3.5 text-[#6b3df0]" />
                  {uploadingQr ? "Uploading QR..." : paymentQrUrl ? "Replace Payment QR Code" : "Upload Payment QR Code"}
                  <input
                    type="file"
                    accept="image/*"
                    className="hidden"
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      if (f) void handlePaymentQrUpload(f);
                    }}
                  />
                </label>
                <input
                  value={paymentUpiId}
                  onChange={(e) => setPaymentUpiId(e.target.value)}
                  placeholder="Event UPI ID (optional)"
                  className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs"
                />
              </div>
              <input
                value={paymentInstructions}
                onChange={(e) => setPaymentInstructions(e.target.value)}
                placeholder="Payment instructions displayed to students (optional)"
                className="min-h-[40px] w-full rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs"
              />
              {paymentQrUrl && (
                <div className="flex items-center gap-3 pt-1">
                  <img src={paymentQrUrl} alt="Event Payment QR preview" className="h-16 w-16 rounded-xl bg-white object-contain p-1" />
                  <span className="text-[11px] text-emerald-600 dark:text-emerald-400">
                    Event-specific Payment QR active (Save Event Details to persist).
                  </span>
                </div>
              )}
            </div>
            {exploreMeta?.venues && (
              <div className="text-[11px] text-[var(--text-secondary)]">
                Venue: <strong>{eventDetail.venue_name || "Custom / Campus"}</strong>
              </div>
            )}
            <button
              type="submit"
              disabled={updateEventMutation.isPending}
              className="inline-flex min-h-[42px] items-center gap-2 rounded-full bg-[#6b3df0] px-5 py-2 text-xs font-bold text-white"
            >
              <Save className="h-3.5 w-3.5" />
              {updateEventMutation.isPending ? "Saving..." : "Save Event Details"}
            </button>
          </form>

          <div className="space-y-4 lg:col-span-5">
            <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
              <h2 className="text-base font-black">Ticket Categories &amp; Inventory</h2>
              <div className="mt-3 space-y-2.5">
                {eventDetail.ticket_types.map((tt) => (
                  <div key={tt.id} className="rounded-2xl border border-[var(--border)] bg-[var(--bg)] p-3.5 text-xs">
                    <div className="flex items-center justify-between font-bold">
                      <span>{tt.name}</span>
                      <span className="text-[#6b3df0]">{tt.price_paise === 0 ? "FREE" : formatPaiseToInr(tt.price_paise)}</span>
                    </div>
                    <div className="mt-2 grid grid-cols-2 gap-1.5 text-[11px] text-[var(--text-secondary)] sm:grid-cols-4">
                      <span>Available: <strong>{tt.available_count}</strong></span>
                      <span title="Seats currently locked in an unpaid 15-min checkout">
                        Unpaid Hold: <strong>{tt.reserved_count ?? 0}</strong>
                      </span>
                      <span title="Paid bookings awaiting Finance verification">
                        Pending Verify: <strong>{tt.pending_verification_count ?? 0}</strong>
                      </span>
                      <span>Confirmed: <strong>{tt.confirmed_count ?? 0}</strong></span>
                    </div>
                  </div>
                ))}
              </div>

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  addTierMutation.mutate();
                }}
                className="mt-4 space-y-3 border-t border-[var(--border)] pt-4"
              >
                <div className="text-xs font-bold">Add Ticket Tier</div>
                <div>
                  <label htmlFor="tier-name-input" className="mb-1 block text-[11px] font-semibold text-[var(--text-secondary)]">
                    Tier Name *
                  </label>
                  <input
                    id="tier-name-input"
                    required
                    value={tierName}
                    onChange={(e) => setTierName(e.target.value)}
                    placeholder="e.g. Early Bird, VIP"
                    className="min-h-[40px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-1.5 text-xs"
                  />
                </div>
                <div className="grid grid-cols-2 gap-2.5">
                  <div>
                    <label htmlFor="tier-price-input" className="mb-1 block text-[11px] font-semibold text-[var(--text-secondary)]">
                      Price (₹, 0 = Free)
                    </label>
                    <input
                      id="tier-price-input"
                      type="number"
                      min="0"
                      value={tierPriceInr}
                      onChange={(e) => setTierPriceInr(e.target.value)}
                      placeholder="0"
                      className="min-h-[40px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label htmlFor="tier-capacity-input" className="mb-1 block text-[11px] font-semibold text-[var(--text-secondary)]">
                      Capacity (Seats)
                    </label>
                    <input
                      id="tier-capacity-input"
                      type="number"
                      min="1"
                      value={tierCap}
                      onChange={(e) => setTierCap(e.target.value)}
                      placeholder="50"
                      className="min-h-[40px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-1.5 text-xs"
                    />
                  </div>
                </div>
                <button
                  type="submit"
                  disabled={addTierMutation.isPending}
                  className="inline-flex min-h-[38px] w-full items-center justify-center gap-1.5 rounded-full border border-[#6b3df0] text-xs font-bold text-[#6b3df0] hover:bg-[#f3effd]"
                >
                  <Plus className="h-3.5 w-3.5" /> Add Tier
                </button>
              </form>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: Registrations, Attendee CSV Verification & Centralized Payment Info */}
      {tab === "registrations" && (
        <div className="space-y-6">
          {registrations?.summary && (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
              <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4">
                <div className="text-[11px] font-bold text-[var(--text-secondary)]">REGISTRATIONS</div>
                <div className="mt-1 text-2xl font-black">{registrations.summary.total_registrations}</div>
              </div>
              <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4">
                <div className="text-[11px] font-bold text-[var(--text-secondary)]">CONFIRMED</div>
                <div className="mt-1 text-2xl font-black text-emerald-600 dark:text-emerald-400">
                  {registrations.summary.confirmed}
                </div>
              </div>
              <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4">
                <div className="text-[11px] font-bold text-[var(--text-secondary)]">PENDING FINANCE</div>
                <div className="mt-1 text-2xl font-black text-amber-500">
                  {registrations.summary.pending_verification}
                </div>
              </div>
              <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4">
                <div className="text-[11px] font-bold text-[var(--text-secondary)]">CHECKED IN</div>
                <div className="mt-1 text-2xl font-black text-[#6b3df0]">{registrations.summary.checked_in}</div>
              </div>
              <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4">
                <div className="text-[11px] font-bold text-[var(--text-secondary)]">CONFIRMED REVENUE</div>
                <div className="mt-1 text-2xl font-black">
                  {formatPaiseToInr(registrations.summary.confirmed_revenue_paise)}
                </div>
              </div>
            </div>
          )}

          {/* Event Payment QR & Bank Statement Auto-Reconciliation */}
          {eventDetail && (
            <EventBankStatementUploader
              eventId={eventId}
              eventTitle={eventDetail.title}
            />
          )}

          {/* Event Payment QR & Attendee CSV Verification Strip */}
          <div className="grid gap-4 lg:grid-cols-12">
            {(eventDetail?.payment_qr_url || merchant) && (
              <div className="flex flex-col justify-between gap-4 rounded-3xl border border-[#6b3df0]/25 bg-[#f3effd] p-5 dark:bg-[#20193a] sm:flex-row lg:col-span-5">
                <div className="space-y-2">
                  <div className="inline-flex items-center gap-1.5 text-xs font-extrabold uppercase tracking-wider text-[#6b3df0] dark:text-[#b49eff]">
                    <ShieldCheck className="h-4 w-4" />
                    {eventDetail?.payment_qr_url ? "Event Payment QR Code" : "Centralized Event Payment QR"}
                  </div>
                  <div className="text-sm font-black">{merchant?.merchant_display_name || eventDetail?.organization_name}</div>
                  <div className="font-mono text-xs font-bold text-emerald-700 dark:text-emerald-400">
                    {eventDetail?.payment_upi_id || merchant?.merchant_upi_id || "Event UPI QR"}
                  </div>
                  <p className="text-[11px] text-[var(--text-secondary)]">
                    {eventDetail?.payment_instructions ||
                      "Students scan this QR during paid checkout and submit their UTR for bank CSV reconciliation."}
                  </p>
                  {isSuperAdmin && (
                    <Link href="/super-admin/merchant" className="inline-block text-xs font-bold text-[#6b3df0] hover:underline">
                      Manage Central Merchant Config →
                    </Link>
                  )}
                </div>
                <div className="flex shrink-0 items-center justify-center rounded-2xl bg-white p-3">
                  {(eventDetail?.payment_qr_url || merchant?.merchant_qr_url) ? (
                    <img
                      src={eventDetail?.payment_qr_url || merchant?.merchant_qr_url || ""}
                      alt="Event Payment QR"
                      className="h-24 w-24 object-contain"
                    />
                  ) : merchant ? (
                    <QRCodeSVG value={`upi://pay?pa=${encodeURIComponent(merchant.merchant_upi_id)}&pn=${encodeURIComponent(merchant.merchant_display_name)}&cu=INR`} size={96} />
                  ) : null}
                </div>
              </div>
            )}

            <form
              onSubmit={handleCsvVerify}
              className={`space-y-3 rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm ${
                eventDetail?.payment_qr_url || merchant ? "lg:col-span-7" : "lg:col-span-12"
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="flex items-center gap-2 text-sm font-black">
                    <FileSpreadsheet className="h-4 w-4 text-[#6b3df0]" />
                    Verify Attendee / Reference CSV
                  </h2>
                  <p className="text-xs text-[var(--text-secondary)]">
                    Cross-check a CSV (`email`, `booking_reference`, `ticket_reference`, or `utr`) against this event&apos;s registrations.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => void handleExportCsv()}
                  className="inline-flex min-h-[36px] items-center gap-1.5 rounded-full border border-[var(--border)] px-3.5 text-xs font-bold hover:border-[#6b3df0]"
                >
                  <Download className="h-3.5 w-3.5" /> Export Attendees CSV
                </button>
              </div>
              <div className="flex flex-wrap items-center gap-3">
                <input
                  type="file"
                  accept=".csv,text/csv"
                  onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
                  className="text-xs file:mr-3 file:rounded-full file:border-0 file:bg-[#f3effd] file:px-4 file:py-2 file:text-xs file:font-bold file:text-[#6b3df0]"
                />
                <button
                  type="submit"
                  disabled={!csvFile}
                  className="rounded-full bg-[#6b3df0] px-4 py-2 text-xs font-bold text-white disabled:opacity-50"
                >
                  Cross-Check CSV
                </button>
              </div>

              {csvResult && (
                <div className="max-h-52 overflow-y-auto rounded-2xl border border-[var(--border)] bg-[var(--bg)] p-3 text-xs">
                  <div className="mb-2 font-bold">
                    Matched Confirmed: {csvResult.summary.matched_confirmed} · Pending Finance:{" "}
                    {csvResult.summary.matched_pending_verification} · Unmatched: {csvResult.summary.unmatched}
                  </div>
                  <div className="space-y-1">
                    {csvResult.rows.slice(0, 25).map((r) => (
                      <div key={r.row_number} className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-[var(--surface)] px-2.5 py-1.5">
                        <span>
                          Row {r.row_number}: <strong>{r.attendee_name || r.attendee_email || r.booking_reference || "—"}</strong>{" "}
                          <span className="text-[var(--text-secondary)]">({r.match_reason})</span>
                        </span>
                        <StatusBadge status={r.verification_status} />
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </form>
          </div>

          {/* Registrations Table */}
          <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-base font-black">Event Registrations</h2>
              <div className="flex flex-wrap gap-2">
                <input
                  value={regSearch}
                  onChange={(e) => setRegSearch(e.target.value)}
                  placeholder="Search name, email, ref, UTR..."
                  className="min-h-[38px] rounded-full border border-[var(--border)] bg-[var(--bg)] px-4 text-xs"
                />
                <select
                  value={regStatus}
                  onChange={(e) => setRegStatus(e.target.value)}
                  className="min-h-[38px] rounded-full border border-[var(--border)] bg-[var(--bg)] px-3 text-xs font-semibold"
                >
                  <option value="">All Statuses</option>
                  <option value="CONFIRMED">Confirmed</option>
                  <option value="PENDING_VERIFICATION">Pending Finance</option>
                  <option value="PENDING_PAYMENT">Pending Payment</option>
                  <option value="CANCELLED">Cancelled</option>
                </select>
              </div>
            </div>

            {loadingRegs ? (
              <div className="h-32 animate-pulse rounded-2xl bg-[var(--bg)]" />
            ) : !registrations?.items.length ? (
              <div className="py-8 text-center text-xs text-[var(--text-secondary)]">
                No registrations match the current filters.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-[var(--border)] text-[11px] uppercase text-[var(--text-secondary)]">
                    <tr>
                      <th className="py-2.5 pr-3">Booking</th>
                      <th className="py-2.5 pr-3">Attendee</th>
                      <th className="py-2.5 pr-3">Tier / Amount</th>
                      <th className="py-2.5 pr-3">Payment / UTR</th>
                      <th className="py-2.5 pr-3">Ticket Ref</th>
                      <th className="py-2.5 text-right">Entry</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border)]">
                    {registrations.items.map((r) => (
                      <tr key={r.booking_id}>
                        <td className="py-2.5 pr-3">
                          <div className="font-mono font-bold text-[#6b3df0]">{r.booking_reference}</div>
                          <StatusBadge status={r.booking_status} />
                        </td>
                        <td className="py-2.5 pr-3">
                          <div className="font-bold">{r.attendee_name}</div>
                          <div className="text-[var(--text-secondary)]">{r.attendee_email}</div>
                        </td>
                        <td className="py-2.5 pr-3">
                          <div>{r.tier_names} (x{r.ticket_quantity})</div>
                          <div className="font-semibold">
                            {r.total_amount_paise === 0 ? "Free" : formatPaiseToInr(r.total_amount_paise)}
                          </div>
                        </td>
                        <td className="py-2.5 pr-3 font-mono">
                          {r.submitted_utr ? (
                            <span className="rounded bg-[#f3effd] px-2 py-0.5 text-[#6b3df0] dark:bg-[#20193a]">
                              {r.submitted_utr}
                            </span>
                          ) : (
                            <span className="text-[var(--text-secondary)]">{r.payment_attempt_status || "—"}</span>
                          )}
                        </td>
                        <td className="py-2.5 pr-3 font-mono">
                          {r.ticket_references.length ? r.ticket_references.join(", ") : "Pending Confirmation"}
                        </td>
                        <td className="py-2.5 text-right font-bold">
                          {r.checked_in ? (
                            <span className="text-emerald-600 dark:text-emerald-400">CHECKED IN</span>
                          ) : (
                            <span className="text-[var(--text-secondary)]">Not Scanned</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 3: Live Attendance & Reversals */}
      {tab === "operations" && <OperationsSummaryPanel fixedEventId={eventId} allowReversal={true} />}

      {/* TAB 4: Direct Inline Entry Verification / QR Scanner */}
      {tab === "scanner" && <QrScannerPanel fixedEventId={eventId} />}
    </div>
  );
}

export function EventManageDetailPanel({
  eventId,
  backHref,
  backLabel,
}: {
  eventId: string;
  backHref: string;
  backLabel: string;
}) {
  return (
    <Suspense fallback={<div className="h-64 animate-pulse rounded-3xl bg-[var(--surface)]" />}>
      <EventManageDetailInner eventId={eventId} backHref={backHref} backLabel={backLabel} />
    </Suspense>
  );
}
