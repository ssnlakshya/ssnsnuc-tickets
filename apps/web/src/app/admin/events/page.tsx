"use client";

import { EventsManagerPanel } from "@/components/workspaces/EventsManagerPanel";

export default function ClubAdminEventsPage() {
  return (
    <EventsManagerPanel
      titleHeading="Club Events"
      subtitle="Create and publish events directly, configure ticket tiers & event payment QRs, upload bank statements, and manage registrations."
      detailLinkPrefix="/admin/events"
    />
  );
}
