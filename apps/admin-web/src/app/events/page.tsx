"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Plus, Send, XCircle } from "lucide-react";
import { ApiClientError, formatPaiseToInr } from "@ssnsnuc/api-client";
import type { EventSummary, ExploreResponse, OrganizationSummary } from "@ssnsnuc/shared-types";
import { adminApi } from "@/lib/api";
import { useAdminAuth } from "@/components/providers";

export default function AdminEventsPage() {
  const { user } = useAdminAuth();
  const qc = useQueryClient();
  const perms = new Set(user?.permissions || []);
  const canApprove = perms.has("event:approve");

  const [showBuilder, setShowBuilder] = useState(false);
  const [title, setTitle] = useState("");
  const [organizationId, setOrganizationId] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [venueId, setVenueId] = useState("");
  const [shortDesc, setShortDesc] = useState("");
  const [startAt, setStartAt] = useState("");
  const [endAt, setEndAt] = useState("");
  const [ticketName, setTicketName] = useState("General Entry");
  const [priceRupees, setPriceRupees] = useState("0");
  const [capacity, setCapacity] = useState("100");
  const [error, setError] = useState<string | null>(null);

  const { data: events, isLoading } = useQuery<EventSummary[]>({
    queryKey: ["admin-events"],
    queryFn: () => adminApi.get<EventSummary[]>("/api/v1/events/manage"),
  });

  const { data: myOrgs } = useQuery<OrganizationSummary[]>({
    queryKey: ["admin-my-orgs"],
    queryFn: () => adminApi.get<OrganizationSummary[]>("/api/v1/organizations/mine"),
  });

  const { data: meta } = useQuery<ExploreResponse>({
    queryKey: ["admin-explore-meta"],
    queryFn: () => adminApi.get<ExploreResponse>("/api/v1/events/explore"),
  });

  const createEventMutation = useMutation({
    mutationFn: () => {
      const targetOrgId = organizationId || myOrgs?.[0]?.id;
      const pricePaise = Math.round(Number(priceRupees || "0") * 100);
      return adminApi.post<EventSummary>("/api/v1/events", {
        organization_id: targetOrgId,
        category_id: categoryId || undefined,
        venue_id: venueId || undefined,
        title,
        short_description: shortDesc || undefined,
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
      setError(null);
      qc.invalidateQueries({ queryKey: ["admin-events"] });
    },
    onError: (err) => {
      setError(err instanceof ApiClientError ? err.message : "Failed to create event.");
    },
  });

  const submitMutation = useMutation({
    mutationFn: (id: string) => adminApi.post(`/api/v1/events/${id}/submit`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin-events"] }),
  });

  const decideMutation = useMutation({
    mutationFn: ({ id, decision }: { id: string; decision: "APPROVE" | "REQUEST_CHANGES" | "REJECT" }) =>
      adminApi.post(`/api/v1/events/${id}/approval`, { decision }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin-events"] }),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight sm:text-2xl">Events &amp; Publication Approvals</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Create club events, configure ticket capacities, and manage publication approvals.
          </p>
        </div>
        {(myOrgs?.length || 0) > 0 && (
          <button
            type="button"
            onClick={() => setShowBuilder((s) => !s)}
            className="inline-flex min-h-[40px] items-center gap-2 rounded-full bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-500"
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
          className="space-y-4 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4 sm:p-5"
        >
          <h2 className="font-bold">New Draft Event</h2>
          {error && <div className="rounded-xl bg-red-500/10 p-3 text-xs text-red-400">{error}</div>}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <select
              value={organizationId || myOrgs?.[0]?.id || ""}
              onChange={(e) => setOrganizationId(e.target.value)}
              className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-base sm:text-sm"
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
              className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-base sm:text-sm"
            />
            <select
              value={categoryId}
              onChange={(e) => setCategoryId(e.target.value)}
              className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-base sm:text-sm"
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
              className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-base sm:text-sm"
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
              className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-base sm:text-sm"
            />
            <input
              type="datetime-local"
              required
              value={endAt}
              onChange={(e) => setEndAt(e.target.value)}
              className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-base sm:text-sm"
            />
          </div>
          <input
            value={shortDesc}
            onChange={(e) => setShortDesc(e.target.value)}
            placeholder="Short summary"
            className="min-h-[42px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-base sm:text-sm"
          />
          <div className="grid gap-3 sm:grid-cols-3">
            <input
              required
              value={ticketName}
              onChange={(e) => setTicketName(e.target.value)}
              placeholder="Initial Ticket Tier Name"
              className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-base sm:text-sm"
            />
            <input
              type="number"
              min="0"
              value={priceRupees}
              onChange={(e) => setPriceRupees(e.target.value)}
              placeholder="Price in INR (0 for Free)"
              className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-base sm:text-sm"
            />
            <input
              type="number"
              min="1"
              value={capacity}
              onChange={(e) => setCapacity(e.target.value)}
              placeholder="Capacity"
              className="min-h-[42px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-base sm:text-sm"
            />
          </div>
          <button
            type="submit"
            disabled={createEventMutation.isPending}
            className="min-h-[42px] w-full rounded-full bg-indigo-600 px-5 py-2 text-xs font-semibold text-white sm:w-auto"
          >
            {createEventMutation.isPending ? "Creating..." : "Save Draft Event"}
          </button>
        </form>
      )}

      {isLoading ? (
        <div className="h-48 animate-pulse rounded-2xl bg-[var(--surface)]" />
      ) : (
        <>
          {/* Smartphone Card View */}
          <div className="space-y-3 md:hidden">
            {(events || []).map((ev) => (
              <div key={ev.id} className="space-y-3 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-xs font-semibold text-indigo-400">{ev.organization_name}</div>
                    <div className="font-bold">{ev.title}</div>
                  </div>
                  <span className="shrink-0 rounded-full bg-indigo-500/15 px-2.5 py-0.5 text-[10px] font-bold text-indigo-400">
                    {ev.status}
                  </span>
                </div>
                <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
                  <span>{ev.is_free ? "Free" : formatPaiseToInr(ev.min_price_paise)}</span>
                  <span>{ev.total_available} available</span>
                </div>
                <div className="flex flex-wrap gap-2">
                  {(ev.status === "DRAFT" || ev.status === "CHANGES_REQUESTED") && (
                    <button
                      type="button"
                      onClick={() => submitMutation.mutate(ev.id)}
                      className="inline-flex min-h-[36px] items-center gap-1 rounded-full bg-amber-500/20 px-3 py-1 text-xs font-semibold text-amber-300"
                    >
                      <Send className="h-3 w-3" /> Submit
                    </button>
                  )}
                  {canApprove && ev.status === "PENDING_APPROVAL" && (
                    <>
                      <button
                        type="button"
                        onClick={() => decideMutation.mutate({ id: ev.id, decision: "APPROVE" })}
                        className="inline-flex min-h-[36px] items-center gap-1 rounded-full bg-emerald-500/20 px-3 py-1 text-xs font-semibold text-emerald-300"
                      >
                        <Check className="h-3 w-3" /> Approve
                      </button>
                      <button
                        type="button"
                        onClick={() => decideMutation.mutate({ id: ev.id, decision: "REQUEST_CHANGES" })}
                        className="inline-flex min-h-[36px] items-center gap-1 rounded-full bg-red-500/20 px-3 py-1 text-xs font-semibold text-red-300"
                      >
                        <XCircle className="h-3 w-3" /> Changes
                      </button>
                    </>
                  )}
                </div>
              </div>
            ))}
          </div>

          {/* Tablet & Desktop Table View */}
          <div className="hidden overflow-x-auto rounded-2xl border border-[var(--border)] bg-[var(--surface)] md:block">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-[var(--border)] text-xs uppercase text-[var(--text-secondary)]">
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
                    <td className="px-4 py-3 font-semibold">{ev.title}</td>
                    <td className="px-4 py-3 text-xs text-[var(--text-secondary)]">{ev.organization_name}</td>
                    <td className="px-4 py-3 text-xs">{ev.is_free ? "Free" : formatPaiseToInr(ev.min_price_paise)}</td>
                    <td className="px-4 py-3 text-xs">{ev.total_available}</td>
                    <td className="px-4 py-3">
                      <span className="rounded-full bg-indigo-500/15 px-2.5 py-0.5 text-[11px] font-bold text-indigo-400">
                        {ev.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex gap-2">
                        {(ev.status === "DRAFT" || ev.status === "CHANGES_REQUESTED") && (
                          <button
                            type="button"
                            onClick={() => submitMutation.mutate(ev.id)}
                            className="inline-flex items-center gap-1 rounded-full bg-amber-500/20 px-3 py-1 text-xs font-semibold text-amber-300"
                          >
                            <Send className="h-3 w-3" /> Submit
                          </button>
                        )}
                        {canApprove && ev.status === "PENDING_APPROVAL" && (
                          <>
                            <button
                              type="button"
                              onClick={() => decideMutation.mutate({ id: ev.id, decision: "APPROVE" })}
                              className="inline-flex items-center gap-1 rounded-full bg-emerald-500/20 px-3 py-1 text-xs font-semibold text-emerald-300"
                            >
                              <Check className="h-3 w-3" /> Approve
                            </button>
                            <button
                              type="button"
                              onClick={() => decideMutation.mutate({ id: ev.id, decision: "REQUEST_CHANGES" })}
                              className="inline-flex items-center gap-1 rounded-full bg-red-500/20 px-3 py-1 text-xs font-semibold text-red-300"
                            >
                              <XCircle className="h-3 w-3" /> Changes
                            </button>
                          </>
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
