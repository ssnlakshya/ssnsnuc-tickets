"use client";

import { EventsManagerPanel } from "@/components/workspaces/EventsManagerPanel";

export default function SuperAdminEventsPage() {
  return (
    <EventsManagerPanel
      titleHeading="Events & Publication Approvals"
      subtitle="Review submitted club events, approve publications, or request changes."
      detailLinkPrefix="/super-admin/events"
    />
  );
}
