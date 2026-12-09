import type { Metadata } from "next";
import "./globals.css";
import { AdminProviders } from "@/components/providers";
import { AdminShell } from "@/components/AdminShell";

export const metadata: Metadata = {
  title: "SSN SNUC Tickets — Administration & Operations Portal",
  description: "SSN Lakshya operations, club approvals, centralized UPI reconciliation, and QR check-in.",
};

export default function AdminRootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <AdminProviders>
          <AdminShell>{children}</AdminShell>
        </AdminProviders>
      </body>
    </html>
  );
}
