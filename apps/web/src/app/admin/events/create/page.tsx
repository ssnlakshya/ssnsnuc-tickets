"use client";

import { EventsManagerPanel } from "@/components/workspaces/EventsManagerPanel";

export default function ClubAdminCreateEventPage() {
  return (
    <EventsManagerPanel
      titleHeading="Create Club Event"
      subtitle="Build your event schedule, venue, and ticket pricing tiers."
      defaultShowBuilder={true}
      detailLinkPrefix="/admin/events"
    />
  );
}
