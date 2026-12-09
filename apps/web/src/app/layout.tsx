import type { Metadata } from "next";
import "./globals.css";
import { Providers } from "@/components/providers";
import { SiteShell } from "@/components/SiteShell";

export const metadata: Metadata = {
  title: "SSN SNUC Tickets — Managed by SSN Lakshya",
  description:
    "Unified platform for SSN & SNUC event discovery, Instincts passes, centralized UPI ticketing, club operations, and QR check-in.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Providers>
          <SiteShell>{children}</SiteShell>
        </Providers>
      </body>
    </html>
  );
}
