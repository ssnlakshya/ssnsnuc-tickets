"use client";

import { useParams } from "next/navigation";
import { OperationsSummaryPanel } from "@/components/workspaces/OperationsSummaryPanel";

export default function OperationsEventSummaryPage() {
  const { id } = useParams<{ id: string }>();
  return <OperationsSummaryPanel fixedEventId={id} allowReversal={false} />;
}
