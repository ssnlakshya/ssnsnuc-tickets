"use client";

import { EventsManagerPanel } from "@/components/workspaces/EventsManagerPanel";

export default function SuperAdminEventsPage() {
  return (
    <EventsManagerPanel
      titleHeading="Platform Events"
      subtitle="Oversee all campus club events, festival schedules, registrations, and bank statement reconciliation."
      detailLinkPrefix="/super-admin/events"
    />
  );
}
