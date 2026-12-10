import type { Metadata } from "next";
import { JetBrains_Mono, Plus_Jakarta_Sans } from "next/font/google";
import "./globals.css";
import { Providers } from "@/components/providers";
import { SiteShell } from "@/components/SiteShell";
import { ToastProvider } from "@/components/ui/ToastProvider";

const plusJakarta = Plus_Jakarta_Sans({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700", "800"],
  variable: "--font-sans",
  display: "swap",
});

const jetBrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  weight: ["500", "600", "700"],
  variable: "--font-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: "SSN SNUC Tickets — Managed by SSN Lakshya",
  description:
    "Unified platform for SSN & SNUC event discovery, Instincts passes, centralized UPI ticketing, club operations, and QR check-in.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${plusJakarta.variable} ${jetBrainsMono.variable}`}>
      <body className="antialiased">
        <Providers>
          <ToastProvider>
            <SiteShell>{children}</SiteShell>
          </ToastProvider>
        </Providers>
      </body>
    </html>
  );
}
