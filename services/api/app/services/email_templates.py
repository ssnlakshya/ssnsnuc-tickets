import html
from typing import Any, List, Tuple


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def render_branded_email(
    *,
    subject: str,
    headline: str,
    body_paragraphs: List[str],
    highlight_code: str | None = None,
    cta_label: str | None = None,
    cta_url: str | None = None,
    meta_rows: List[Tuple[str, str]] | None = None,
) -> Tuple[str, str]:
    """Render escaped responsive HTML + plain-text email pair for SSN SNUC Tickets."""
    safe_subject = _esc(subject)
    safe_headline = _esc(headline)

    text_lines = [headline, "=" * len(headline), ""]
    for idx, p in enumerate(body_paragraphs):
        text_lines.append(p)
        if idx == 1 and highlight_code:
            text_lines.extend(["", highlight_code, ""])
    if highlight_code and len(body_paragraphs) < 2:
        text_lines.extend(["", highlight_code, ""])
    if meta_rows:
        text_lines.append("")
        for k, v in meta_rows:
            text_lines.append(f"{k}: {v}")
    if cta_label and cta_url:
        text_lines.append("")
        text_lines.append(f"{cta_label}: {cta_url}")
    text_lines.extend(["", "SSN SNUC Tickets"])
    plain_text = "\n".join(text_lines)

    code_html = ""
    if highlight_code:
        code_html = (
            '<div style="margin:20px 0;padding:18px 24px;border-radius:14px;background:#f3effd;'
            'border:1px solid #d9ccfb;text-align:center;font-size:30px;font-weight:800;'
            f'letter-spacing:10px;color:#4c1d95;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;">{_esc(highlight_code)}</div>'
        )

    para_html_parts = []
    for idx, p in enumerate(body_paragraphs):
        para_html_parts.append(
            f'<p style="margin:0 0 14px;color:#3f3f46;font-size:15px;line-height:1.6;">{_esc(p)}</p>'
        )
        if idx == 1 and code_html:
            para_html_parts.append(code_html)
    if code_html and len(body_paragraphs) < 2:
        para_html_parts.append(code_html)
    html_paragraphs = "".join(para_html_parts)

    meta_html = ""
    if meta_rows:
        rows_html = "".join(
            f'<tr><td style="padding:6px 0;color:#71717a;font-size:13px;">{_esc(k)}</td>'
            f'<td style="padding:6px 0;color:#18181b;font-size:13px;font-weight:600;text-align:right;">{_esc(v)}</td></tr>'
            for k, v in meta_rows
        )
        meta_html = (
            '<table role="presentation" style="width:100%;border-collapse:collapse;background:#f8f7fa;'
            f'border-radius:12px;padding:12px 16px;margin:16px 0;">{rows_html}</table>'
        )

    cta_html = ""
    if cta_label and cta_url:
        cta_html = (
            '<div style="margin:22px 0;">'
            f'<a href="{_esc(cta_url)}" style="display:inline-block;background:#6b3df0;color:#ffffff;'
            'text-decoration:none;font-weight:700;font-size:14px;padding:12px 24px;border-radius:999px;">'
            f"{_esc(cta_label)}</a></div>"
        )

    body_html = f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1.0"><title>{safe_subject}</title></head>
<body style="margin:0;padding:24px;background:#f4f4f7;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;">
  <div style="max-width:560px;margin:0 auto;background:#ffffff;border-radius:18px;overflow:hidden;border:1px solid #e4e4e7;">
    <div style="background:#18181f;padding:20px 28px;color:#ffffff;">
      <div style="font-size:11px;letter-spacing:1.4px;text-transform:uppercase;color:#a78bfa;font-weight:700;">SSN Lakshya</div>
      <div style="font-size:18px;font-weight:800;margin-top:4px;">SSN SNUC Tickets</div>
    </div>
    <div style="padding:28px;">
      <h1 style="margin:0 0 16px;font-size:21px;color:#18181b;font-weight:800;">{safe_headline}</h1>
      {html_paragraphs}
      {meta_html}
      {cta_html}
    </div>
    <div style="background:#f8f7fa;padding:16px 28px;border-top:1px solid #e4e4e7;font-size:12px;color:#71717a;">
      SSN College of Engineering &amp; Shiv Nadar University Chennai · Support: lakshya@ssn.edu.in
    </div>
  </div>
</body>
</html>"""
    return plain_text, body_html


def render_otp_email(*, otp: str, expiry_seconds: int, purpose: str) -> Tuple[str, str, str]:
    mins = max(1, expiry_seconds // 60)
    if purpose == "RESET_PASSWORD":
        subject = "Reset your password — SSN SNUC Tickets"
        headline = "Reset your password"
        intro = "Use the verification code below to reset your password."
    else:
        subject = "Verify your email — SSN SNUC Tickets"
        headline = "Welcome to SSN SNUC Tickets!"
        intro = "Use the verification code below to complete your registration."

    plain_text, body_html = render_branded_email(
        subject=subject,
        headline=headline,
        body_paragraphs=[
            intro,
            "Enter this 6-digit verification code:",
            f"This code expires in {mins} minutes.",
            "Do not share this code with anyone.",
            "If you did not request this verification, you can ignore this email.",
        ],
        highlight_code=otp,
    )
    return subject, plain_text, body_html


def render_club_member_added_email(*, student_name: str, club_name: str, web_url: str) -> Tuple[str, str, str]:
    subject = f"You have been added to {club_name}"
    plain_text, body_html = render_branded_email(
        subject=subject,
        headline=f"You have been added to {club_name}",
        body_paragraphs=[
            f"Hi {student_name},",
            f"You have been assigned as a Club Member of {club_name} on SSN SNUC Tickets.",
            "You can now access the Club Operations workspace using your existing student account.",
            "Once you are assigned to an event, you will be able to validate tickets and manage attendee check-ins for that event.",
            "No additional account or password is required.",
        ],
        cta_label="Open Club Operations",
        cta_url=f"{web_url.rstrip('/')}/operations",
    )
    return subject, plain_text, body_html
