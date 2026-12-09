"use client";

import { EventsManagerPanel } from "@/components/workspaces/EventsManagerPanel";

export default function ClubAdminEventsPage() {
  return (
    <EventsManagerPanel
      titleHeading="Club Events"
      subtitle="Create draft events, configure ticket capacities, and submit for Super Admin approval."
      detailLinkPrefix="/admin/events"
    />
  );
}
