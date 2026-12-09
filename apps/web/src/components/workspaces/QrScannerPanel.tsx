"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, ArrowLeft, Camera, CameraOff, CheckCircle2, Flashlight, Keyboard, XCircle } from "lucide-react";
import { Html5Qrcode } from "html5-qrcode";
import { ApiClientError } from "@ssnsnuc/api-client";
import { api } from "@/lib/api";

interface AssignedEvent {
  event_id: string;
  title: string;
  venue_name?: string | null;
  checkpoints: Array<{ id: string; name: string }>;
}

interface ScanOutcome {
  outcome: string;
  message: string;
  attendee_name?: string;
  event_name?: string;
  ticket_tier?: string;
  ticket_reference?: string;
  checked_in_at?: string;
  original_checked_in_at?: string;
}

export function QrScannerPanel({ fixedEventId }: { fixedEventId?: string }) {
  const qc = useQueryClient();
  const [selectedEventId, setSelectedEventId] = useState(fixedEventId || "");
  const [manualCode, setManualCode] = useState("");
  const [cameraActive, setCameraActive] = useState(false);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const [cameras, setCameras] = useState<Array<{ id: string; label: string }>>([]);
  const [activeCamId, setActiveCamId] = useState("");
  const [torchOn, setTorchOn] = useState(false);
  const [lastOutcome, setLastOutcome] = useState<ScanOutcome | null>(null);

  const scannerRef = useRef<Html5Qrcode | null>(null);
  const cooldownRef = useRef<number>(0);
  const inFlightRef = useRef<boolean>(false);

  const { data: events } = useQuery<AssignedEvent[]>({
    queryKey: ["scanner-assigned-events"],
    queryFn: async () => {
      const list = await api.get<AssignedEvent[]>("/api/v1/operations/assigned-events");
      if (list.length && !selectedEventId && !fixedEventId) setSelectedEventId(list[0].event_id);
      return list;
    },
  });

  const { data: myActivity } = useQuery<
    Array<{ id: string; event_title: string; ticket_reference: string; attendee_name: string; checked_in_at: string }>
  >({
    queryKey: ["my-scan-activity"],
    queryFn: () => api.get("/api/v1/operations/my-activity"),
  });

  const activeEventId = fixedEventId || selectedEventId || events?.[0]?.event_id || "";
  const activeEvent = events?.find((e) => e.event_id === activeEventId);

  const playFeedback = (admitted: boolean) => {
    try {
      if (typeof navigator !== "undefined" && "vibrate" in navigator) {
        navigator.vibrate(admitted ? [60] : [120, 60, 120]);
      }
    } catch {
      // ignore unsupported
    }
  };

  const checkInMutation = useMutation({
    mutationFn: (payload: { qr_token?: string; ticket_reference?: string }) =>
      api.post<ScanOutcome>(`/api/v1/operations/events/${activeEventId}/check-in`, {
        ...payload,
        checkpoint_id: activeEvent?.checkpoints?.[0]?.id,
      }),
    onSuccess: (res) => {
      setLastOutcome(res);
      playFeedback(res.outcome === "ADMITTED");
      qc.invalidateQueries({ queryKey: ["my-scan-activity"] });
      inFlightRef.current = false;
    },
    onError: (err) => {
      setLastOutcome({
        outcome: "ERROR",
        message: err instanceof ApiClientError ? err.message : "Network error — admission not verified.",
      });
      playFeedback(false);
      inFlightRef.current = false;
    },
  });

  const stopCamera = async () => {
    if (scannerRef.current) {
      try {
        if (scannerRef.current.isScanning) await scannerRef.current.stop();
        scannerRef.current.clear();
      } catch {
        // ignore
      }
      scannerRef.current = null;
    }
    setCameraActive(false);
    setTorchOn(false);
  };

  const startCamera = async (preferredId?: string) => {
    setCameraError(null);
    try {
      const devices = await Html5Qrcode.getCameras();
      if (!devices.length) {
        setCameraError("No camera detected. Use manual ticket code entry below.");
        return;
      }
      setCameras(devices.map((d) => ({ id: d.id, label: d.label || "Camera" })));
      const rear = devices.find((d) => /back|rear|environment/i.test(d.label)) || devices[devices.length - 1];
      const camId = preferredId || rear.id;
      setActiveCamId(camId);

      await stopCamera();
      const qr = new Html5Qrcode("qr-reader-region");
      scannerRef.current = qr;

      await qr.start(
        camId,
        { fps: 10, qrbox: { width: 240, height: 240 } },
        (decodedText) => {
          const now = Date.now();
          if (inFlightRef.current || now - cooldownRef.current < 2500 || !activeEventId) return;
          cooldownRef.current = now;
          inFlightRef.current = true;
          checkInMutation.mutate({ qr_token: decodedText });
        },
        () => {}
      );
      setCameraActive(true);
    } catch (e) {
      setCameraError(
        e instanceof Error
          ? `Camera unavailable (${e.message}). Grant permission or use manual code entry.`
          : "Camera unavailable."
      );
    }
  };

  const toggleTorch = async () => {
    if (!scannerRef.current) return;
    try {
      await scannerRef.current.applyVideoConstraints({
        advanced: [{ torch: !torchOn }] as unknown as MediaTrackConstraintSet[],
      });
      setTorchOn((t) => !t);
    } catch {
      setCameraError("Torch is not supported on this device/browser.");
    }
  };

  useEffect(() => {
    return () => {
      void stopCamera();
    };
  }, []);

  const isAdmitted = lastOutcome?.outcome === "ADMITTED";
  const isDuplicate = lastOutcome?.outcome === "ALREADY_CHECKED_IN";

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <Link href="/operations" className="inline-flex items-center gap-1.5 text-xs font-bold text-[#6b3df0]">
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Assigned Events
          </Link>
          <h1 className="mt-1 text-xl font-black tracking-tight sm:text-2xl">
            Gate QR Scanner {activeEvent ? `· ${activeEvent.title}` : ""}
          </h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Scan attendee QR passes or enter ticket codes manually. All admission decisions are verified server-side.
          </p>
        </div>
      </div>

      {!fixedEventId && (
        <select
          value={activeEventId}
          onChange={(e) => setSelectedEventId(e.target.value)}
          className="min-h-[44px] w-full rounded-2xl border border-[var(--border)] bg-[var(--surface)] px-4 py-2.5 text-sm font-semibold"
        >
          {(events || []).map((ev) => (
            <option key={ev.event_id} value={ev.event_id}>
              {ev.title} ({ev.venue_name || "Campus"})
            </option>
          ))}
        </select>
      )}

      {lastOutcome && (
        <div
          className={`rounded-3xl border p-5 ${
            isAdmitted
              ? "border-emerald-500 bg-emerald-500/15 text-emerald-700 dark:text-emerald-200"
              : isDuplicate
                ? "border-amber-500 bg-amber-500/15 text-amber-700 dark:text-amber-200"
                : "border-red-500 bg-red-500/15 text-red-700 dark:text-red-200"
          }`}
        >
          <div className="flex items-center gap-3">
            {isAdmitted ? (
              <CheckCircle2 className="h-8 w-8 shrink-0 text-emerald-500" />
            ) : isDuplicate ? (
              <AlertTriangle className="h-8 w-8 shrink-0 text-amber-500" />
            ) : (
              <XCircle className="h-8 w-8 shrink-0 text-red-500" />
            )}
            <div>
              <div className="text-lg font-black">{lastOutcome.message}</div>
              {lastOutcome.attendee_name && (
                <div className="text-sm font-semibold">
                  {lastOutcome.attendee_name} · {lastOutcome.ticket_tier} ({lastOutcome.ticket_reference})
                </div>
              )}
              {lastOutcome.checked_in_at && (
                <div className="text-xs opacity-80">
                  Checked in at {new Date(lastOutcome.checked_in_at).toLocaleTimeString()}
                </div>
              )}
              {lastOutcome.original_checked_in_at && (
                <div className="text-xs opacity-80">
                  Original scan: {new Date(lastOutcome.original_checked_in_at).toLocaleString()}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      <div className="space-y-4 rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <button
            type="button"
            disabled={!activeEventId}
            onClick={() => (cameraActive ? void stopCamera() : void startCamera())}
            className="inline-flex min-h-[42px] items-center gap-2 rounded-full bg-[#6b3df0] px-5 text-xs font-bold text-white disabled:opacity-40"
          >
            {cameraActive ? <CameraOff className="h-4 w-4" /> : <Camera className="h-4 w-4" />}
            {cameraActive ? "Stop Camera" : "Start Rear Camera Scanner"}
          </button>

          {cameraActive && (
            <div className="flex items-center gap-2">
              {cameras.length > 1 && (
                <select
                  value={activeCamId}
                  onChange={(e) => void startCamera(e.target.value)}
                  className="min-h-[38px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-2.5 text-xs"
                >
                  {cameras.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.label}
                    </option>
                  ))}
                </select>
              )}
              <button
                type="button"
                onClick={() => void toggleTorch()}
                className="inline-flex min-h-[38px] items-center gap-1 rounded-full border border-[var(--border)] px-3 text-xs font-semibold"
              >
                <Flashlight className="h-3.5 w-3.5" /> {torchOn ? "Torch On" : "Torch"}
              </button>
            </div>
          )}
        </div>

        {cameraError && (
          <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-600 dark:text-amber-300">
            {cameraError}
          </div>
        )}

        <div id="qr-reader-region" className="mx-auto w-full max-w-sm overflow-hidden rounded-2xl bg-black/40" />
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (!manualCode.trim() || !activeEventId) return;
          checkInMutation.mutate({ ticket_reference: manualCode.trim() });
          setManualCode("");
        }}
        className="flex flex-col gap-2 rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-4 sm:flex-row"
      >
        <div className="relative flex-1">
          <Keyboard className="absolute left-3 top-3 h-4 w-4 text-[var(--text-secondary)]" />
          <input
            value={manualCode}
            onChange={(e) => setManualCode(e.target.value)}
            placeholder="Manual Ticket Code (e.g. TKT-A1B2C3D4)"
            className="min-h-[42px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] py-2 pl-9 pr-3 text-sm uppercase"
          />
        </div>
        <button
          type="submit"
          disabled={!activeEventId || checkInMutation.isPending}
          className="min-h-[42px] rounded-full bg-emerald-600 px-6 text-xs font-bold text-white disabled:opacity-40"
        >
          Verify &amp; Admit
        </button>
      </form>

      <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5">
        <h2 className="mb-3 text-sm font-bold">My Recent Scan Activity</h2>
        <div className="space-y-2 text-xs">
          {(myActivity || []).slice(0, 8).map((a) => (
            <div key={a.id} className="flex justify-between rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3">
              <div>
                <strong>{a.attendee_name}</strong> · {a.event_title} ({a.ticket_reference})
              </div>
              <span className="text-[var(--text-secondary)]">{new Date(a.checked_in_at).toLocaleTimeString()}</span>
            </div>
          ))}
          {(!myActivity || myActivity.length === 0) && (
            <div className="text-[var(--text-secondary)]">No scans recorded by you yet.</div>
          )}
        </div>
      </div>
    </div>
  );
}
