"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Edit3, FileSpreadsheet, Plus, QrCode, Save, Upload, Users, X } from "lucide-react";
import { ApiClientError, formatPaiseToInr } from "@ssnsnuc/api-client";
import type { EventSummary, ExploreResponse, OrganizationSummary } from "@ssnsnuc/shared-types";
import { api, resolveMediaUrl } from "@/lib/api";
import { useAuth } from "@/components/providers";
import { EventBankStatementUploader } from "@/components/workspaces/EventBankStatementUploader";

export function EventsManagerPanel({
  titleHeading = "Club Events",
  subtitle = "Create and publish events directly, configure tickets & payment QRs, and reconcile bank CSVs.",
  defaultShowBuilder = false,
  detailLinkPrefix = "/admin/events",
}: {
  titleHeading?: string;
  subtitle?: string;
  defaultShowBuilder?: boolean;
  detailLinkPrefix?: string;
}) {
  useAuth();
  const qc = useQueryClient();

  const [showBuilder, setShowBuilder] = useState(defaultShowBuilder);
  const [title, setTitle] = useState("");
  const [organizationId, setOrganizationId] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [venueId, setVenueId] = useState("");
  const [shortDesc, setShortDesc] = useState("");
  const [posterUrl, setPosterUrl] = useState("");
  const [uploadingPoster, setUploadingPoster] = useState(false);
  const [paymentQrUrl, setPaymentQrUrl] = useState("");
  const [uploadingQr, setUploadingQr] = useState(false);
  const [paymentUpiId, setPaymentUpiId] = useState("");
  const [paymentInstructions, setPaymentInstructions] = useState("");
  const [bankUploadEvent, setBankUploadEvent] = useState<{ id: string; title: string } | null>(null);
  const [eligibilityPolicy, setEligibilityPolicy] = useState("SSN_SNUC");
  const [startAt, setStartAt] = useState("");
  const [endAt, setEndAt] = useState("");
  const [ticketName, setTicketName] = useState("General Entry");
  const [priceRupees, setPriceRupees] = useState("0");
  const [capacity, setCapacity] = useState("100");
  const [saveAsDraft, setSaveAsDraft] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Edit Event & Payment QR Modal State
  const [editingEvent, setEditingEvent] = useState<EventSummary | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editShortDesc, setEditShortDesc] = useState("");
  const [editPosterUrl, setEditPosterUrl] = useState("");
  const [editUploadingPoster, setEditUploadingPoster] = useState(false);
  const [editQrUrl, setEditQrUrl] = useState("");
  const [editUploadingQr, setEditUploadingQr] = useState(false);
  const [editUpiId, setEditUpiId] = useState("");
  const [editInstructions, setEditInstructions] = useState("");
  const [editError, setEditError] = useState<string | null>(null);

  const openEditModal = (ev: EventSummary) => {
    setEditingEvent(ev);
    setEditTitle(ev.title || "");
    setEditShortDesc(ev.short_description || "");
    setEditPosterUrl(ev.poster_url || "");
    setEditQrUrl(ev.payment_qr_url || "");
    setEditUpiId(ev.payment_upi_id || "");
    setEditInstructions(ev.payment_instructions || "");
    setEditError(null);
  };

  const { data: events, isLoading } = useQuery<EventSummary[]>({
    queryKey: ["manage-events"],
    queryFn: () => api.get<EventSummary[]>("/api/v1/events/manage"),
  });

  const { data: myOrgs } = useQuery<OrganizationSummary[]>({
    queryKey: ["my-manage-orgs"],
    queryFn: () => api.get<OrganizationSummary[]>("/api/v1/organizations/mine"),
  });

  const { data: meta } = useQuery<ExploreResponse>({
    queryKey: ["explore-meta-events"],
    queryFn: () => api.get<ExploreResponse>("/api/v1/events/explore"),
  });

  const createEventMutation = useMutation({
    mutationFn: () => {
      const targetOrgId = organizationId || myOrgs?.[0]?.id;
      const pricePaise = Math.round(Number(priceRupees || "0") * 100);
      return api.post<EventSummary>("/api/v1/events", {
        organization_id: targetOrgId,
        category_id: categoryId || undefined,
        venue_id: venueId || undefined,
        title,
        short_description: shortDesc || undefined,
        poster_url: posterUrl || undefined,
        payment_qr_url: paymentQrUrl || undefined,
        payment_upi_id: paymentUpiId.trim() || undefined,
        payment_instructions: paymentInstructions.trim() || undefined,
        eligibility_policy: eligibilityPolicy,
        publish_immediately: !saveAsDraft,
        start_at: new Date(startAt).toISOString(),
        end_at: new Date(endAt).toISOString(),
        ticket_types: [
          {
            name: ticketName,
            price_paise: pricePaise,
            total_capacity: Number(capacity || "50"),
          },
        ],
      });
    },
    onSuccess: () => {
      setShowBuilder(false);
      setTitle("");
      setShortDesc("");
      setPosterUrl("");
      setPaymentQrUrl("");
      setPaymentUpiId("");
      setPaymentInstructions("");
      setError(null);
      qc.invalidateQueries({ queryKey: ["manage-events"] });
    },
    onError: (err) => {
      setError(err instanceof ApiClientError ? err.message : "Failed to create event.");
    },
  });

  const publishMutation = useMutation({
    mutationFn: (id: string) => api.post(`/api/v1/events/${id}/publish`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["manage-events"] }),
  });

  const updateEventMutation = useMutation({
    mutationFn: () => {
      if (!editingEvent) throw new Error("No event selected.");
      return api.patch<EventSummary>(`/api/v1/events/${editingEvent.id}`, {
        title: editTitle.trim() || undefined,
        short_description: editShortDesc.trim() || undefined,
        poster_url: editPosterUrl.trim() || undefined,
        payment_qr_url: editQrUrl.trim() || undefined,
        payment_upi_id: editUpiId.trim() || undefined,
        payment_instructions: editInstructions.trim() || undefined,
      });
    },
    onSuccess: () => {
      setEditingEvent(null);
      setEditError(null);
      qc.invalidateQueries({ queryKey: ["manage-events"] });
    },
    onError: (err) => {
      setEditError(err instanceof ApiClientError ? err.message : "Could not update event.");
    },
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-black tracking-tight sm:text-2xl">{titleHeading}</h1>
          <p className="text-sm text-[var(--text-secondary)]">{subtitle}</p>
        </div>
        {(myOrgs?.length || 0) > 0 && (
          <button
            type="button"
            onClick={() => setShowBuilder((s) => !s)}
            className="inline-flex min-h-[40px] items-center gap-2 rounded-full bg-[#6b3df0] px-4 py-2 text-xs font-bold text-white hover:bg-[#5a2ee0]"
          >
            <Plus className="h-4 w-4" />
            Create Event
          </button>
        )}
      </div>

      {showBuilder && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createEventMutation.mutate();
          }}
          className="space-y-4 rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm"
        >
          <h2 className="font-bold">Create New Event</h2>
          {error && <div className="rounded-xl bg-red-500/10 p-3 text-xs text-red-500">{error}</div>}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <select
              value={organizationId || myOrgs?.[0]?.id || ""}
              onChange={(e) => setOrganizationId(e.target.value)}
              className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
            >
              {(myOrgs || []).map((o) => (
                <option key={o.id} value={o.id}>
                  {o.name}
                </option>
              ))}
            </select>
            <input
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Event title"
              className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
            />
            <select
              value={categoryId}
              onChange={(e) => setCategoryId(e.target.value)}
              className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
            >
              <option value="">Select Category</option>
              {(meta?.categories || []).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
            <select
              value={venueId}
              onChange={(e) => setVenueId(e.target.value)}
              className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
            >
              <option value="">Select Venue</option>
              {(meta?.venues || []).map((v) => (
                <option key={v.id} value={v.id}>
                  {v.name} ({v.institution})
                </option>
              ))}
            </select>
            <input
              type="datetime-local"
              required
              value={startAt}
              onChange={(e) => setStartAt(e.target.value)}
              className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
            />
            <input
              type="datetime-local"
              required
              value={endAt}
              onChange={(e) => setEndAt(e.target.value)}
              className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
            />
          </div>
          <input
            value={shortDesc}
            onChange={(e) => setShortDesc(e.target.value)}
            placeholder="Short summary"
            className="min-h-[42px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
          />
          <div className="grid gap-3 sm:grid-cols-2">
            <select
              value={eligibilityPolicy}
              onChange={(e) => setEligibilityPolicy(e.target.value)}
              className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
            >
              <option value="SSN_SNUC">SSN &amp; SNUC Students</option>
              <option value="SSN_ONLY">SSN Students Only</option>
              <option value="SNUC_ONLY">SNUC Students Only</option>
              <option value="ALL_INCLUDING_EXTERNAL">Open to External Attendees</option>
            </select>
            <label className="flex min-h-[42px] cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed border-[var(--border)] bg-[var(--bg)] px-3 text-xs font-semibold hover:border-[#6b3df0]">
              <Upload className="h-3.5 w-3.5 text-[#6b3df0]" />
              {uploadingPoster ? "Uploading Poster..." : posterUrl ? "Poster Ready (Replace)" : "Upload Event Poster (Optional)"}
              <input
                type="file"
                accept="image/*"
                className="hidden"
                onChange={async (e) => {
                  const f = e.target.files?.[0];
                  if (!f) return;
                  setUploadingPoster(true);
                  try {
                    const fd = new FormData();
                    fd.append("file", f);
                    fd.append("folder", "posters");
                    const up = await api.post<{ url: string }>("/api/v1/uploads/image", fd);
                    setPosterUrl(up.url);
                  } catch (err) {
                    setError(err instanceof ApiClientError ? err.message : "Poster upload failed.");
                  } finally {
                    setUploadingPoster(false);
                  }
                }}
              />
            </label>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <input
              required
              value={ticketName}
              onChange={(e) => setTicketName(e.target.value)}
              placeholder="Initial Ticket Tier Name"
              className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
            />
            <input
              type="number"
              min="0"
              value={priceRupees}
              onChange={(e) => setPriceRupees(e.target.value)}
              placeholder="Price in INR (0 for Free)"
              className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
            />
            <input
              type="number"
              min="1"
              value={capacity}
              onChange={(e) => setCapacity(e.target.value)}
              placeholder="Capacity"
              className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
            />
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="flex min-h-[42px] cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed border-[#6b3df0]/40 bg-[#f3effd]/40 px-3 text-xs font-bold text-[#6b3df0] hover:border-[#6b3df0] dark:bg-[#20193a]/50">
              <QrCode className="h-3.5 w-3.5" />
              {uploadingQr
                ? "Uploading Payment QR..."
                : paymentQrUrl
                  ? "Payment QR Code Uploaded (Replace)"
                  : "Upload Payment QR Code (Optional — can add via Edit)"}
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
                    fd.append("folder", "event-qr");
                    const up = await api.post<{ url: string }>("/api/v1/uploads/image", fd);
                    setPaymentQrUrl(up.url);
                    setError(null);
                  } catch (err) {
                    setError(err instanceof ApiClientError ? err.message : "Payment QR upload failed.");
                  } finally {
                    setUploadingQr(false);
                  }
                }}
              />
            </label>
            <input
              value={paymentUpiId}
              onChange={(e) => setPaymentUpiId(e.target.value)}
              placeholder="Event UPI ID (optional deep-link ID)"
              className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
            />
          </div>
          {paymentQrUrl && (
            <div className="flex items-center gap-3 rounded-2xl border border-emerald-500/30 bg-emerald-500/5 p-3">
              <img
                src={resolveMediaUrl(paymentQrUrl)}
                alt="Uploaded event payment QR"
                className="h-14 w-14 rounded-lg bg-white object-contain p-1"
              />
              <span className="text-xs font-semibold text-emerald-600 dark:text-emerald-400">
                Students booking this paid event will scan this uploaded Event QR code directly.
              </span>
            </div>
          )}
          <input
            value={paymentInstructions}
            onChange={(e) => setPaymentInstructions(e.target.value)}
            placeholder="UPI payment instructions shown to students during checkout (optional)"
            className="min-h-[42px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
          />
          <div className="flex flex-wrap items-center justify-between gap-3">
            <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-[var(--text-secondary)]">
              <input
                type="checkbox"
                checked={saveAsDraft}
                onChange={(e) => setSaveAsDraft(e.target.checked)}
                className="h-4 w-4 rounded border-[var(--border)] accent-[#6b3df0]"
              />
              Save as Draft instead of publishing immediately
            </label>
            <button
              type="submit"
              disabled={createEventMutation.isPending}
              className="min-h-[42px] rounded-full bg-[#6b3df0] px-5 py-2 text-xs font-bold text-white"
            >
              {createEventMutation.isPending
                ? "Creating..."
                : saveAsDraft
                  ? "Save Draft Event"
                  : "Create & Publish Event"}
            </button>
          </div>
        </form>
      )}

      {bankUploadEvent && (
        <EventBankStatementUploader
          eventId={bankUploadEvent.id}
          eventTitle={bankUploadEvent.title}
          onClose={() => setBankUploadEvent(null)}
        />
      )}

      {editingEvent && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
        >
          <div className="max-h-[92vh] w-full max-w-xl overflow-y-auto rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 shadow-2xl">
            <div className="flex items-start justify-between gap-4 border-b border-[var(--border)] pb-4">
              <div>
                <h2 className="text-lg font-black">Edit Event &amp; Payment QR</h2>
                <p className="text-xs text-[var(--text-secondary)]">
                  Upload or replace the event&apos;s UPI Payment QR scan, instructions, or summary.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setEditingEvent(null)}
                aria-label="Close edit modal"
                className="flex h-8 w-8 items-center justify-center rounded-full border border-[var(--border)] text-[var(--text-secondary)] hover:bg-[var(--bg)]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                setEditError(null);
                updateEventMutation.mutate();
              }}
              className="mt-4 space-y-4"
            >
              {editError && <div className="rounded-xl bg-red-500/10 p-3 text-xs text-red-500">{editError}</div>}

              <div>
                <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">Event Title</label>
                <input
                  required
                  value={editTitle}
                  onChange={(e) => setEditTitle(e.target.value)}
                  className="min-h-[42px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">Short Summary</label>
                <input
                  value={editShortDesc}
                  onChange={(e) => setEditShortDesc(e.target.value)}
                  placeholder="Short event summary"
                  className="min-h-[42px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
                />
              </div>

              <div className="space-y-3 rounded-2xl border border-[#6b3df0]/25 bg-[#f3effd]/40 p-4 dark:bg-[#20193a]/50">
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 text-xs font-bold text-[#6b3df0] dark:text-[#b49eff]">
                    <QrCode className="h-4 w-4" /> Event Payment QR Scan
                  </span>
                  {editQrUrl ? (
                    <span className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[10px] font-bold text-emerald-700 dark:text-emerald-300">
                      QR Ready
                    </span>
                  ) : (
                    <span className="rounded-full bg-amber-500/15 px-2.5 py-0.5 text-[10px] font-bold text-amber-700 dark:text-amber-300">
                      Not Uploaded Yet
                    </span>
                  )}
                </div>

                <div className="flex flex-col items-center gap-4 sm:flex-row">
                  {editQrUrl && (
                    <img
                      src={resolveMediaUrl(editQrUrl)}
                      alt="Event Payment QR preview"
                      className="h-24 w-24 shrink-0 rounded-xl border border-[var(--border)] bg-white object-contain p-1.5"
                    />
                  )}
                  <div className="w-full space-y-2.5">
                    <label className="flex min-h-[42px] cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed border-[#6b3df0]/50 bg-[var(--surface)] px-3 text-xs font-bold text-[#6b3df0] hover:border-[#6b3df0]">
                      <Upload className="h-3.5 w-3.5" />
                      {editUploadingQr
                        ? "Uploading QR Scan..."
                        : editQrUrl
                          ? "Change / Replace Payment QR Code"
                          : "Upload Payment QR Code"}
                      <input
                        type="file"
                        accept="image/*"
                        className="hidden"
                        onChange={async (e) => {
                          const f = e.target.files?.[0];
                          if (!f) return;
                          setEditUploadingQr(true);
                          setEditError(null);
                          try {
                            const fd = new FormData();
                            fd.append("file", f);
                            fd.append("folder", "event-qr");
                            const up = await api.post<{ url: string }>("/api/v1/uploads/image", fd);
                            setEditQrUrl(up.url);
                          } catch (err) {
                            setEditError(err instanceof ApiClientError ? err.message : "Payment QR upload failed.");
                          } finally {
                            setEditUploadingQr(false);
                          }
                        }}
                      />
                    </label>
                    <input
                      value={editUpiId}
                      onChange={(e) => setEditUpiId(e.target.value)}
                      placeholder="Event UPI ID (optional deep-link ID)"
                      className="min-h-[40px] w-full rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs"
                    />
                  </div>
                </div>

                <input
                  value={editInstructions}
                  onChange={(e) => setEditInstructions(e.target.value)}
                  placeholder="Payment instructions shown to students (optional)"
                  className="min-h-[40px] w-full rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">Event Poster</label>
                <label className="flex min-h-[40px] cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed border-[var(--border)] bg-[var(--bg)] px-3 text-xs font-semibold hover:border-[#6b3df0]">
                  <Upload className="h-3.5 w-3.5 text-[#6b3df0]" />
                  {editUploadingPoster ? "Uploading Poster..." : editPosterUrl ? "Replace Poster Image" : "Upload Event Poster"}
                  <input
                    type="file"
                    accept="image/*"
                    className="hidden"
                    onChange={async (e) => {
                      const f = e.target.files?.[0];
                      if (!f) return;
                      setEditUploadingPoster(true);
                      setEditError(null);
                      try {
                        const fd = new FormData();
                        fd.append("file", f);
                        fd.append("folder", "posters");
                        const up = await api.post<{ url: string }>("/api/v1/uploads/image", fd);
                        setEditPosterUrl(up.url);
                      } catch (err) {
                        setEditError(err instanceof ApiClientError ? err.message : "Poster upload failed.");
                      } finally {
                        setEditUploadingPoster(false);
                      }
                    }}
                  />
                </label>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border)] pt-4">
                <Link
                  href={`${detailLinkPrefix}/${editingEvent.id}`}
                  className="text-xs font-bold text-[#6b3df0] hover:underline"
                >
                  Open full event details &amp; ticket tiers →
                </Link>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setEditingEvent(null)}
                    className="min-h-[40px] rounded-full border border-[var(--border)] px-4 py-2 text-xs font-bold"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={updateEventMutation.isPending || editUploadingQr || editUploadingPoster}
                    className="inline-flex min-h-[40px] items-center gap-1.5 rounded-full bg-[#6b3df0] px-5 py-2 text-xs font-bold text-white hover:bg-[#5a2ee0] disabled:opacity-50"
                  >
                    <Save className="h-3.5 w-3.5" />
                    {updateEventMutation.isPending ? "Saving..." : "Save Changes"}
                  </button>
                </div>
              </div>
            </form>
          </div>
        </div>
      )}

      {isLoading ? (
        <div className="h-48 animate-pulse rounded-2xl bg-[var(--surface)]" />
      ) : (
        <>
          <div className="space-y-3 md:hidden">
            {(events || []).map((ev) => (
              <div key={ev.id} className="space-y-3 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-xs font-semibold text-[#6b3df0]">{ev.organization_name}</div>
                    <Link href={`${detailLinkPrefix}/${ev.id}`} className="font-bold hover:underline">
                      {ev.title}
                    </Link>
                  </div>
                  <span className="shrink-0 rounded-full bg-[#f3effd] px-2.5 py-0.5 text-[10px] font-bold text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]">
                    {ev.status}
                  </span>
                </div>
                <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
                  <span>{ev.is_free ? "Free" : formatPaiseToInr(ev.min_price_paise)}</span>
                  <div className="flex items-center gap-2">
                    {!ev.is_free && (
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                          ev.payment_qr_url
                            ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                            : "bg-amber-500/15 text-amber-700 dark:text-amber-300"
                        }`}
                      >
                        {ev.payment_qr_url ? "QR Ready" : "QR Needed"}
                      </span>
                    )}
                    <span>{ev.total_available} available</span>
                  </div>
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => openEditModal(ev)}
                    className="inline-flex min-h-[36px] items-center gap-1 rounded-full border border-[var(--border)] bg-[var(--bg)] px-3 py-1 text-xs font-bold hover:border-[#6b3df0]"
                  >
                    <Edit3 className="h-3 w-3 text-[#6b3df0]" /> Edit / QR
                  </button>
                  <button
                    type="button"
                    onClick={() => setBankUploadEvent({ id: ev.id, title: ev.title })}
                    className="inline-flex min-h-[36px] items-center gap-1 rounded-full border border-[#6b3df0]/40 bg-[#f3effd]/50 px-3 py-1 text-xs font-bold text-[#6b3df0] dark:bg-[#20193a]"
                  >
                    <FileSpreadsheet className="h-3 w-3" /> Upload Bank Statement
                  </button>
                  <Link
                    href={`${detailLinkPrefix}/${ev.id}?tab=registrations`}
                    className="inline-flex min-h-[36px] items-center gap-1 rounded-full border border-[var(--border)] px-3 py-1 text-xs font-semibold hover:border-[#6b3df0]"
                  >
                    <Users className="h-3 w-3 text-[#6b3df0]" /> Registrations
                  </Link>
                  <Link
                    href={`${detailLinkPrefix}/${ev.id}?tab=scanner`}
                    className="inline-flex min-h-[36px] items-center gap-1 rounded-full bg-[#f3effd] px-3 py-1 text-xs font-semibold text-[#6b3df0] dark:bg-[#20193a]"
                  >
                    <QrCode className="h-3 w-3" /> Verify Entry
                  </Link>
                  {(ev.status === "DRAFT" || ev.status === "CHANGES_REQUESTED" || ev.status === "PENDING_APPROVAL") && (
                    <button
                      type="button"
                      onClick={() => publishMutation.mutate(ev.id)}
                      disabled={publishMutation.isPending}
                      className="inline-flex min-h-[36px] items-center gap-1 rounded-full bg-emerald-500/20 px-3 py-1 text-xs font-semibold text-emerald-600 dark:text-emerald-300"
                    >
                      <Check className="h-3 w-3" /> Publish
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>

          <div className="hidden overflow-x-auto rounded-3xl border border-[var(--border)] bg-[var(--surface)] shadow-sm md:block">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-[var(--border)] bg-[var(--bg)] text-xs uppercase text-[var(--text-secondary)]">
                <tr>
                  <th className="px-4 py-3">Event</th>
                  <th className="px-4 py-3">Club</th>
                  <th className="px-4 py-3">Price</th>
                  <th className="px-4 py-3">Avail</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]">
                {(events || []).map((ev) => (
                  <tr key={ev.id}>
                    <td className="px-4 py-3 font-semibold">
                      <Link href={`${detailLinkPrefix}/${ev.id}`} className="hover:text-[#6b3df0] hover:underline">
                        {ev.title}
                      </Link>
                    </td>
                    <td className="px-4 py-3 text-xs text-[var(--text-secondary)]">{ev.organization_name}</td>
                    <td className="px-4 py-3 text-xs">
                      <div className="flex items-center gap-1.5">
                        <span>{ev.is_free ? "Free" : formatPaiseToInr(ev.min_price_paise)}</span>
                        {!ev.is_free && (
                          <span
                            className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                              ev.payment_qr_url
                                ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                                : "bg-amber-500/15 text-amber-700 dark:text-amber-300"
                            }`}
                          >
                            {ev.payment_qr_url ? "QR Ready" : "QR Needed"}
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs">{ev.total_available}</td>
                    <td className="px-4 py-3">
                      <span className="rounded-full bg-[#f3effd] px-2.5 py-0.5 text-[11px] font-bold text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]">
                        {ev.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex flex-wrap justify-end gap-1.5">
                        <button
                          type="button"
                          onClick={() => openEditModal(ev)}
                          className="inline-flex items-center gap-1 rounded-full border border-[var(--border)] px-2.5 py-1 text-xs font-bold hover:border-[#6b3df0]"
                        >
                          <Edit3 className="h-3 w-3 text-[#6b3df0]" /> Edit / QR
                        </button>
                        <button
                          type="button"
                          onClick={() => setBankUploadEvent({ id: ev.id, title: ev.title })}
                          className="inline-flex items-center gap-1 rounded-full border border-[#6b3df0]/40 bg-[#f3effd]/60 px-2.5 py-1 text-xs font-bold text-[#6b3df0] hover:bg-[#e8e0fc] dark:bg-[#20193a]"
                        >
                          <FileSpreadsheet className="h-3 w-3" /> Upload Bank Statement
                        </button>
                        <Link
                          href={`${detailLinkPrefix}/${ev.id}?tab=registrations`}
                          className="inline-flex items-center gap-1 rounded-full border border-[var(--border)] px-2.5 py-1 text-xs font-semibold hover:border-[#6b3df0]"
                        >
                          <Users className="h-3 w-3 text-[#6b3df0]" /> Registrations
                        </Link>
                        <Link
                          href={`${detailLinkPrefix}/${ev.id}?tab=scanner`}
                          className="inline-flex items-center gap-1 rounded-full bg-[#f3effd] px-2.5 py-1 text-xs font-semibold text-[#6b3df0] dark:bg-[#20193a]"
                        >
                          <QrCode className="h-3 w-3" /> Verify Entry
                        </Link>
                        {(ev.status === "DRAFT" || ev.status === "CHANGES_REQUESTED" || ev.status === "PENDING_APPROVAL") && (
                          <button
                            type="button"
                            onClick={() => publishMutation.mutate(ev.id)}
                            disabled={publishMutation.isPending}
                            className="inline-flex items-center gap-1 rounded-full bg-emerald-500/20 px-3 py-1 text-xs font-semibold text-emerald-600 dark:text-emerald-300"
                          >
                            <Check className="h-3 w-3" /> Publish
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
