import Link from "next/link";

export default function VerifyEmailRedirectPage() {
  return (
    <div className="mx-auto max-w-md py-12 text-center">
      <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-8 shadow-sm">
        <h1 className="text-xl font-black">Gmail OTP Verification</h1>
        <p className="mt-2 text-sm text-[var(--text-secondary)]">
          Student email verification is completed directly inside the 3-step registration workflow.
        </p>
        <Link
          href="/register"
          className="mt-5 inline-block rounded-full bg-[#6b3df0] px-6 py-2.5 text-sm font-bold text-white"
        >
          Go to Student Registration
        </Link>
      </div>
    </div>
  );
}
