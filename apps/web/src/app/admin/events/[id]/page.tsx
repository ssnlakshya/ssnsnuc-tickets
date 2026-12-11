"use client";

import { useParams } from "next/navigation";
import { EventManageDetailPanel } from "@/components/workspaces/EventManageDetailPanel";

export default function ClubAdminEventDetailPage() {
  const { id } = useParams<{ id: string }>();
  return (
    <EventManageDetailPanel
      eventId={id}
      backHref="/admin/events"
      backLabel="Back to Club Events"
    />
  );
}
