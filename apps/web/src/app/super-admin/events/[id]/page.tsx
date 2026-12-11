"use client";

import { useParams } from "next/navigation";
import { EventManageDetailPanel } from "@/components/workspaces/EventManageDetailPanel";

export default function SuperAdminEventDetailPage() {
  const { id } = useParams<{ id: string }>();
  return (
    <EventManageDetailPanel
      eventId={id}
      backHref="/super-admin/events"
      backLabel="Back to Events & Approvals"
    />
  );
}
