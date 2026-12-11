"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, KeyRound, Plus, Power, ShieldCheck, UserPlus } from "lucide-react";
import { ApiClientError } from "@ssnsnuc/api-client";
import { api } from "@/lib/api";

interface ClubAdminAccount {
  assignment_id: string;
  user_id: string;
  full_name: string;
  email: string;
  username?: string | null;
  is_active: boolean;
  is_suspended: boolean;
  must_change_password: boolean;
  last_login_at?: string | null;
}

interface ClubWithAccounts {
  id: string;
  name: string;
  slug: string;
  org_type: string;
  institution: string;
  description?: string | null;
  contact_email?: string | null;
  verification_status: string;
  is_active: boolean;
  member_count: number;
  admin_accounts: ClubAdminAccount[];
}

export default function SuperAdminClubsPage() {
  const qc = useQueryClient();
  const [showCreate, setShowCreate] = useState(false);

  // Create Club + optional initial Club Admin state
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [orgType, setOrgType] = useState("CLUB");
  const [institution, setInstitution] = useState<"SSN" | "SNUC" | "BOTH">("SSN");
  const [description, setDescription] = useState("");
  const [contactEmail, setContactEmail] = useState("");
  const [logoUrl, setLogoUrl] = useState("");
  const [adminFullName, setAdminFullName] = useState("");
  const [adminEmail, setAdminEmail] = useState("");
  const [adminUsername, setAdminUsername] = useState("");
  const [tempPassword, setTempPassword] = useState("");

  // Add account to existing club
  const [addingToClubId, setAddingToClubId] = useState<string | null>(null);
  const [extraName, setExtraName] = useState("");
  const [extraEmail, setExtraEmail] = useState("");
  const [extraUsername, setExtraUsername] = useState("");
  const [extraTempPass, setExtraTempPass] = useState("");

  // Reset access state
  const [resetTarget, setResetTarget] = useState<{ clubId: string; userId: string; label: string } | null>(null);
  const [resetTempPass, setResetTempPass] = useState("");

  const [banner, setBanner] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const { data: clubs, isLoading } = useQuery<ClubWithAccounts[]>({
    queryKey: ["sa-clubs"],
    queryFn: () => api.get<ClubWithAccounts[]>("/api/v1/super-admin/clubs"),
  });

  const createClubMutation = useMutation({
    mutationFn: () =>
      api.post<{ admin_account?: { promoted_existing_user?: boolean } }>("/api/v1/super-admin/clubs", {
        name,
        slug: slug || undefined,
        org_type: orgType,
        institution,
        description: description || undefined,
        contact_email: contactEmail || undefined,
        logo_url: logoUrl || undefined,
        admin_full_name: adminFullName || undefined,
        admin_email: adminEmail || undefined,
        admin_username: adminUsername || undefined,
        temporary_password: tempPassword || undefined,
      }),
    onSuccess: (res) => {
      setShowCreate(false);
      setName("");
      setSlug("");
      setDescription("");
      setContactEmail("");
      setLogoUrl("");
      setAdminFullName("");
      setAdminEmail("");
      setAdminUsername("");
      setTempPassword("");
      setErr(null);
      setBanner(
        res?.admin_account?.promoted_existing_user
          ? "Club created and existing student account promoted to Club Admin (keeps existing password)."
          : "Club created and Club Admin provisioned securely."
      );
      qc.invalidateQueries({ queryKey: ["sa-clubs"] });
    },
    onError: (e) => setErr(e instanceof ApiClientError ? e.message : "Could not create club."),
  });

  const addAccountMutation = useMutation({
    mutationFn: (clubId: string) =>
      api.post<{ promoted_existing_user?: boolean }>(`/api/v1/super-admin/clubs/${clubId}/accounts`, {
        full_name: extraName,
        email: extraEmail.trim(),
        username: extraUsername.trim() || undefined,
        temporary_password: extraTempPass.trim() || undefined,
      }),
    onSuccess: (res) => {
      setAddingToClubId(null);
      setExtraName("");
      setExtraEmail("");
      setExtraUsername("");
      setExtraTempPass("");
      setErr(null);
      setBanner(
        res?.promoted_existing_user
          ? "Existing student account updated with Club Admin role for this club (existing password retained)."
          : "Club Admin account provisioned. Password change will be required on first login."
      );
      qc.invalidateQueries({ queryKey: ["sa-clubs"] });
    },
    onError: (e) => setErr(e instanceof ApiClientError ? e.message : "Could not provision Club Admin."),
  });

  const toggleActiveMutation = useMutation({
    mutationFn: ({ clubId, userId, isActive }: { clubId: string; userId: string; isActive: boolean }) =>
      api.patch(`/api/v1/super-admin/clubs/${clubId}/accounts/${userId}`, { is_active: isActive }),
    onSuccess: () => {
      setBanner("Club Admin account status updated.");
      qc.invalidateQueries({ queryKey: ["sa-clubs"] });
    },
    onError: (e) => setErr(e instanceof ApiClientError ? e.message : "Could not update account."),
  });

  const resetAccessMutation = useMutation({
    mutationFn: ({ clubId, userId, password }: { clubId: string; userId: string; password: string }) =>
      api.post(`/api/v1/super-admin/clubs/${clubId}/accounts/${userId}/reset-access`, {
        temporary_password: password,
      }),
    onSuccess: () => {
      setResetTarget(null);
      setResetTempPass("");
      setBanner("Temporary password set and all existing sessions revoked.");
      qc.invalidateQueries({ queryKey: ["sa-clubs"] });
    },
    onError: (e) => setErr(e instanceof ApiClientError ? e.message : "Could not reset access."),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black tracking-tight">Clubs &amp; Club Admin Provisioning</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Create official campus clubs and provision predefined Club Admin accounts with temporary credentials.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowCreate((s) => !s)}
          className="inline-flex items-center gap-2 rounded-full bg-[#6b3df0] px-5 py-2.5 text-xs font-bold text-white hover:bg-[#5a2ee0]"
        >
          <Plus className="h-4 w-4" /> Create Club Account
        </button>
      </div>

      {banner && <div className="rounded-2xl border border-emerald-500/30 bg-emerald-500/10 p-3.5 text-sm text-emerald-700 dark:text-emerald-400">{banner}</div>}
      {err && <div className="rounded-2xl border border-red-500/30 bg-red-500/10 p-3.5 text-sm text-red-600 dark:text-red-400">{err}</div>}

      {showCreate && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createClubMutation.mutate();
          }}
          className="space-y-4 rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 shadow-sm"
        >
          <h2 className="text-base font-black">Create Club &amp; Provision Initial Club Head</h2>
          <div className="grid gap-3 sm:grid-cols-3">
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Club name (e.g. Music Club)"
              className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm"
            />
            <input
              value={slug}
              onChange={(e) => setSlug(e.target.value)}
              placeholder="Identifier slug (optional)"
              className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm"
            />
            <select
              value={institution}
              onChange={(e) => setInstitution(e.target.value as "SSN" | "SNUC" | "BOTH")}
              className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm"
            >
              <option value="SSN">SSN</option>
              <option value="SNUC">SNUC</option>
              <option value="BOTH">SSN &amp; SNUC</option>
            </select>
            <select
              value={orgType}
              onChange={(e) => setOrgType(e.target.value)}
              className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm"
            >
              <option value="CLUB">Club</option>
              <option value="TECHNICAL_CLUB">Technical Club</option>
              <option value="CULTURAL_CLUB">Cultural Club</option>
              <option value="DEPARTMENT">Department</option>
              <option value="FESTIVAL_TEAM">Festival Team</option>
            </select>
            <input
              value={contactEmail}
              onChange={(e) => setContactEmail(e.target.value)}
              placeholder="Official club email (optional)"
              className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm"
            />
            <input
              value={logoUrl}
              onChange={(e) => setLogoUrl(e.target.value)}
              placeholder="Logo URL (optional)"
              className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm"
            />
          </div>
          <input
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Club description"
            className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm"
          />

          <div className="border-t border-[var(--border)] pt-4">
            <div className="text-xs font-extrabold uppercase tracking-wider text-[#6b3df0]">
              Initial Club Head Account (Email Compulsory)
            </div>
            <p className="mt-1 text-xs text-[var(--text-secondary)]">
              Enter an existing student&apos;s email to promote their role directly, or enter a new email with a temporary password.
            </p>
            <div className="mt-3 grid gap-3 sm:grid-cols-4">
              <input
                type="email"
                required
                value={adminEmail}
                onChange={(e) => setAdminEmail(e.target.value)}
                placeholder="Club Head Email *"
                className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm"
              />
              <input
                required
                value={adminFullName}
                onChange={(e) => setAdminFullName(e.target.value)}
                placeholder="Club Head Full Name *"
                className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm"
              />
              <input
                value={adminUsername}
                onChange={(e) => setAdminUsername(e.target.value)}
                placeholder="Username (optional, no @)"
                className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm"
              />
              <input
                type="password"
                minLength={8}
                value={tempPassword}
                onChange={(e) => setTempPassword(e.target.value)}
                placeholder="Temp password (new accounts)"
                className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={createClubMutation.isPending}
            className="rounded-full bg-[#6b3df0] px-6 py-2.5 text-xs font-bold text-white"
          >
            {createClubMutation.isPending ? "Creating..." : "Create Club & Provision Account"}
          </button>
        </form>
      )}

      {resetTarget && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            resetAccessMutation.mutate({
              clubId: resetTarget.clubId,
              userId: resetTarget.userId,
              password: resetTempPass,
            });
          }}
          className="flex flex-wrap items-center gap-3 rounded-3xl border border-amber-500/40 bg-amber-500/10 p-5"
        >
          <KeyRound className="h-5 w-5 text-amber-500" />
          <div className="text-xs font-bold">Reset access for {resetTarget.label} (revokes all sessions):</div>
          <input
            type="password"
            required
            minLength={8}
            value={resetTempPass}
            onChange={(e) => setResetTempPass(e.target.value)}
            placeholder="New temporary password"
            className="min-h-[38px] flex-1 rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3 text-xs"
          />
          <button type="submit" className="rounded-full bg-[#6b3df0] px-4 py-2 text-xs font-bold text-white">
            Reset &amp; Revoke Sessions
          </button>
          <button
            type="button"
            onClick={() => setResetTarget(null)}
            className="rounded-full border border-[var(--border)] px-3 py-2 text-xs font-semibold"
          >
            Cancel
          </button>
        </form>
      )}

      {isLoading ? (
        <div className="h-44 animate-pulse rounded-3xl bg-[var(--surface)]" />
      ) : (
        <div className="space-y-4">
          {(clubs || []).map((club) => (
            <div key={club.id} className="space-y-4 rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="inline-flex items-center gap-1 rounded-full bg-[#f3effd] px-2.5 py-0.5 text-[11px] font-bold text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]">
                      <Building2 className="h-3 w-3" /> {club.institution}
                    </span>
                    <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-600 dark:text-emerald-400">
                      <ShieldCheck className="h-3.5 w-3.5" /> {club.verification_status}
                    </span>
                    <span className="text-xs text-[var(--text-secondary)]">@{club.slug} · {club.member_count} members</span>
                  </div>
                  <h2 className="mt-1.5 text-lg font-black">{club.name}</h2>
                  {club.description && <p className="text-xs text-[var(--text-secondary)]">{club.description}</p>}
                </div>

                <button
                  type="button"
                  onClick={() => setAddingToClubId(addingToClubId === club.id ? null : club.id)}
                  className="inline-flex items-center gap-1.5 rounded-full border border-[#6b3df0]/40 bg-[#f3effd] px-3.5 py-1.5 text-xs font-bold text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]"
                >
                  <UserPlus className="h-3.5 w-3.5" /> Add Club Admin
                </button>
              </div>

              {addingToClubId === club.id && (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    addAccountMutation.mutate(club.id);
                  }}
                  className="grid gap-2.5 rounded-2xl border border-[var(--border)] bg-[var(--bg)] p-4 sm:grid-cols-5"
                >
                  <input
                    required
                    type="email"
                    value={extraEmail}
                    onChange={(e) => setExtraEmail(e.target.value)}
                    placeholder="Email *"
                    className="rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs"
                  />
                  <input
                    required
                    value={extraName}
                    onChange={(e) => setExtraName(e.target.value)}
                    placeholder="Club Head Name *"
                    className="rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs"
                  />
                  <input
                    value={extraUsername}
                    onChange={(e) => setExtraUsername(e.target.value)}
                    placeholder="Username (optional)"
                    className="rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs"
                  />
                  <input
                    type="password"
                    minLength={8}
                    value={extraTempPass}
                    onChange={(e) => setExtraTempPass(e.target.value)}
                    placeholder="Temp Password (if new user)"
                    className="rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs"
                  />
                  <button
                    type="submit"
                    disabled={addAccountMutation.isPending}
                    className="rounded-full bg-[#6b3df0] px-4 py-2 text-xs font-bold text-white disabled:opacity-50"
                  >
                    {addAccountMutation.isPending ? "Saving..." : "Assign / Provision"}
                  </button>
                </form>
              )}

              <div className="space-y-2 border-t border-[var(--border)] pt-3">
                <div className="text-[11px] font-bold uppercase tracking-wider text-[var(--text-secondary)]">
                  Club Admin Accounts ({club.admin_accounts.length})
                </div>
                {club.admin_accounts.length === 0 ? (
                  <div className="text-xs text-[var(--text-secondary)]">No Club Admin accounts provisioned yet.</div>
                ) : (
                  club.admin_accounts.map((acc) => (
                    <div
                      key={acc.user_id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-[var(--border)] bg-[var(--bg)] px-4 py-3 text-xs"
                    >
                      <div>
                        <span className="font-bold">{acc.full_name}</span> ·{" "}
                        <span className="font-mono text-[#6b3df0]">{acc.username || acc.email}</span>
                        {acc.username && <span className="ml-1.5 text-[var(--text-secondary)]">({acc.email})</span>}
                        {acc.must_change_password && (
                          <span className="ml-2 rounded-full bg-amber-500/20 px-2 py-0.5 text-[10px] font-bold text-amber-600 dark:text-amber-300">
                            Temp Password Pending Change
                          </span>
                        )}
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
                        <button
                          type="button"
                          onClick={() =>
                            setResetTarget({
                              clubId: club.id,
                              userId: acc.user_id,
                              label: acc.username || acc.email,
                            })
                          }
                          className="inline-flex items-center gap-1 rounded-full border border-[var(--border)] px-3 py-1 font-semibold hover:border-[#6b3df0]"
                        >
                          <KeyRound className="h-3 w-3 text-[#6b3df0]" /> Reset Access
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            toggleActiveMutation.mutate({
                              clubId: club.id,
                              userId: acc.user_id,
                              isActive: !acc.is_active,
                            })
                          }
                          className={`inline-flex items-center gap-1 rounded-full border px-3 py-1 font-semibold ${
                            acc.is_active
                              ? "border-red-500/40 text-red-500 hover:bg-red-500/10"
                              : "border-emerald-500/40 text-emerald-600 hover:bg-emerald-500/10"
                          }`}
                        >
                          <Power className="h-3 w-3" /> {acc.is_active ? "Deactivate" : "Activate"}
                        </button>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
