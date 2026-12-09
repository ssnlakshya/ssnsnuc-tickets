"use client";

import { useParams } from "next/navigation";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { OperationsSummaryPanel } from "@/components/workspaces/OperationsSummaryPanel";

export default function ClubAdminEventDetailPage() {
  const { id } = useParams<{ id: string }>();
  return (
    <div className="space-y-5">
      <Link href="/admin/events" className="inline-flex items-center gap-1.5 text-xs font-bold text-[#6b3df0]">
        <ArrowLeft className="h-3.5 w-3.5" /> Back to Club Events
      </Link>
      <OperationsSummaryPanel fixedEventId={id} allowReversal={true} />
    </div>
  );
}
