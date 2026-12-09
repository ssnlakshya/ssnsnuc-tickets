import argparse
import sys

from app.core.config import get_settings
from app.services.email_service import send_email_sync
from app.services.email_templates import render_branded_email


def main() -> int:
    parser = argparse.ArgumentParser(description="Development-only SMTP verification helper")
    parser.add_argument("--to", required=True, help="Explicit test recipient email address")
    args = parser.parse_args()

    settings = get_settings()
    if settings.ENVIRONMENT == "production":
        print("ERROR: verify_smtp is disabled in production.", file=sys.stderr)
        return 1

    plain_text, body_html = render_branded_email(
        subject="SMTP Verification — SSN SNUC Tickets",
        headline="SMTP Configuration Verified",
        body_paragraphs=[
            "This is a development-only verification email confirming that SSN SNUC Tickets SMTP delivery is active.",
            f"Configured SMTP provider: {settings.SMTP_HOST}:{settings.SMTP_PORT} (TLS={settings.SMTP_USE_TLS}, SSL={settings.SMTP_USE_SSL}).",
        ],
    )
    ok, err = send_email_sync(
        args.to.strip(),
        "SMTP Verification — SSN SNUC Tickets",
        plain_text,
        body_html,
        retries=1,
    )
    if ok:
        print(f"OK: Test email delivered via {settings.SMTP_HOST}:{settings.SMTP_PORT} to {args.to.strip()}")
        return 0
    print(f"FAILED: {err}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
