import Link from "next/link";

const ADMIN_WEB_URL = process.env.NEXT_PUBLIC_ADMIN_WEB_URL || "http://localhost:3001";

export function Footer() {
  return (
    <footer className="mt-16 bg-[#1e1e24] text-zinc-300">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="grid gap-10 sm:grid-cols-2 lg:grid-cols-5">
          <div className="space-y-3 lg:col-span-2">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#6b3df0] text-sm font-black text-white">
                SL
              </div>
              <div>
                <div className="text-base font-black tracking-tight text-white">SSN SNUC Tickets</div>
                <div className="text-[11px] font-medium text-zinc-400">Managed by SSN Lakshya</div>
              </div>
            </div>
            <p className="max-w-sm text-xs leading-relaxed text-zinc-400">
              Official campus event discovery, free passes, Instincts ticketing, and centralized UPI collections for SSN
              College of Engineering &amp; Shiv Nadar University Chennai.
            </p>
          </div>

          <div className="space-y-2.5 text-xs">
            <div className="font-bold text-white">Discover</div>
            <ul className="space-y-2 text-zinc-400">
              <li><Link href="/" className="hover:text-white">Explore Campus</Link></li>
              <li><Link href="/search" className="hover:text-white">Search Events</Link></li>
              <li><Link href="/search?is_free=true" className="hover:text-white">Free Registrations</Link></li>
              <li><Link href="/festivals/instincts-2026" className="hover:text-white">Instincts Festival</Link></li>
            </ul>
          </div>

          <div className="space-y-2.5 text-xs">
            <div className="font-bold text-white">Attendee</div>
            <ul className="space-y-2 text-zinc-400">
              <li><Link href="/tickets" className="hover:text-white">My Digital Tickets</Link></li>
              <li><Link href="/saved" className="hover:text-white">Saved Events</Link></li>
              <li><Link href="/profile" className="hover:text-white">Profile &amp; Notifications</Link></li>
              <li><Link href="/login" className="hover:text-white">Sign In / Google SSO</Link></li>
            </ul>
          </div>

          <div className="space-y-2.5 text-xs">
            <div className="font-bold text-white">Organizers &amp; Staff</div>
            <ul className="space-y-2 text-zinc-400">
              <li><a href={ADMIN_WEB_URL} className="hover:text-white">Club Admin Portal</a></li>
              <li><a href={`${ADMIN_WEB_URL}/scanner`} className="hover:text-white">Check-In Scanner</a></li>
              <li><a href={`${ADMIN_WEB_URL}/finance`} className="hover:text-white">Central Finance Desk</a></li>
              <li><Link href="/invitations/accept" className="hover:text-white">Accept Club Invite</Link></li>
            </ul>
          </div>
        </div>

        <div className="mt-10 flex flex-col items-start justify-between gap-3 border-t border-white/10 pt-6 text-[11px] text-zinc-400 sm:flex-row sm:items-center">
          <div>© 2026 SSN Lakshya · SSN SNUC Tickets. Built for SSN &amp; SNUC Campus Life.</div>
          <div className="flex gap-5">
            <span>Centralized Merchant UPI</span>
            <span>Opaque QR Entry Security</span>
          </div>
        </div>
      </div>
    </footer>
  );
}
