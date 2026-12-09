"use client";

import { useParams } from "next/navigation";
import { QrScannerPanel } from "@/components/workspaces/QrScannerPanel";

export default function OperationsEventScannerPage() {
  const { id } = useParams<{ id: string }>();
  return <QrScannerPanel fixedEventId={id} />;
}
