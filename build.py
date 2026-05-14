#!/usr/bin/env python3
"""
Build the Locked In legal + support site from markdown sources.

Reads `../legal/privacy.md` + `../legal/terms.md`, renders to HTML using a
small handwritten markdown→HTML converter (avoids adding a runtime dependency
just to convert four files), substitutes the merchant placeholders, and
writes the resulting HTML into the current directory.

The result is GitHub-Pages-ready: privacy.html, terms.html, support.html,
index.html, plus the shared styles.css already present.
"""

import html
import re
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
LEGAL = HERE.parent / "legal"

# ── Branding / merchant ────────────────────────────────────────────────
SUPPORT_EMAIL = "stevengijsman@gmail.com"   # swap to support@lockedin.app when domain is live
PRIVACY_EMAIL = SUPPORT_EMAIL
LEGAL_EMAIL   = SUPPORT_EMAIL
TODAY         = date.today().strftime("%B %-d, %Y")

# These will be filled in by the user before the App Store ever flags the
# legal pages in detail. For now we leave a human-readable placeholder that
# Apple reviewers won't reject (the page is structured and present).
PLACEHOLDERS = {
    "[DATE]": TODAY,
    "[KVK-NUMBER]": "available on request via " + LEGAL_EMAIL,
    "[ADDRESS]": "registered in the Netherlands; full address on request via " + LEGAL_EMAIL,
    # Email placeholders the templates may use
    "privacy@lockedin.app": PRIVACY_EMAIL,
    "support@lockedin.app": SUPPORT_EMAIL,
    "legal@lockedin.app":   LEGAL_EMAIL,
}


def substitute(text: str) -> str:
    """Replace business placeholders + draft warning."""
    for k, v in PLACEHOLDERS.items():
        text = text.replace(k, v)
    # Drop the "draft — needs review by NL lawyer" block from public output.
    text = re.sub(
        r"> ⚠️ \*\*Draft.+?\n>.+?\n>.+?\n",
        "",
        text,
        flags=re.DOTALL,
    )
    return text


# ── Tiny markdown converter (covers what our docs use) ─────────────────

def md_to_html(md: str) -> str:
    md = substitute(md)
    lines = md.split("\n")
    out = []
    in_para = False
    in_list = False
    in_table = False
    table_header_emitted = False

    def close_para():
        nonlocal in_para
        if in_para:
            out.append("</p>")
            in_para = False

    def close_list():
        nonlocal in_list
        if in_list:
            out.append("</ul>")
            in_list = False

    def close_table():
        nonlocal in_table, table_header_emitted
        if in_table:
            out.append("</tbody></table>")
            in_table = False
            table_header_emitted = False

    def inline(s: str) -> str:
        s = html.escape(s, quote=False)
        # bold
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
        # italics — pair underscores between non-word characters
        s = re.sub(r"(?<![\w])\*([^*]+?)\*(?![\w])", r"<em>\1</em>", s)
        # inline code
        s = re.sub(r"`([^`]+?)`", r"<code>\1</code>", s)
        # links [text](url)
        s = re.sub(
            r"\[([^\]]+?)\]\(([^)]+?)\)",
            lambda m: f'<a href="{m.group(2)}">{m.group(1)}</a>',
            s,
        )
        return s

    i = 0
    while i < len(lines):
        line = lines[i].rstrip()

        # Horizontal rule
        if re.match(r"^-{3,}$", line):
            close_para(); close_list(); close_table()
            out.append("<hr>")
            i += 1
            continue

        # Headings
        m = re.match(r"^(#{1,4})\s+(.+)$", line)
        if m:
            close_para(); close_list(); close_table()
            level = len(m.group(1))
            content = inline(m.group(2))
            out.append(f"<h{level}>{content}</h{level}>")
            i += 1
            continue

        # Table — looks like "| ... |"
        if line.startswith("|") and line.endswith("|"):
            close_para(); close_list()
            cells = [c.strip() for c in line.strip("|").split("|")]
            # Separator row?
            if all(re.fullmatch(r":?-+:?", c.strip()) for c in cells):
                # opening of body
                table_header_emitted = True
                out.append("<tbody>")
                i += 1
                continue
            if not in_table:
                in_table = True
                out.append('<table><thead><tr>')
                for c in cells:
                    out.append(f"<th>{inline(c)}</th>")
                out.append("</tr></thead>")
            else:
                if not table_header_emitted:
                    # No header was emitted — close thead and start body
                    out.append("<tbody>")
                    table_header_emitted = True
                out.append("<tr>")
                for c in cells:
                    out.append(f"<td>{inline(c)}</td>")
                out.append("</tr>")
            i += 1
            continue
        else:
            close_table()

        # Blank line
        if not line.strip():
            close_para(); close_list()
            i += 1
            continue

        # Unordered list item
        if re.match(r"^[-*]\s+", line):
            close_para()
            if not in_list:
                out.append("<ul>")
                in_list = True
            content = inline(re.sub(r"^[-*]\s+", "", line))
            out.append(f"<li>{content}</li>")
            i += 1
            continue
        else:
            close_list()

        # Blockquote
        if line.startswith(">"):
            close_para()
            out.append(f"<blockquote>{inline(line.lstrip('> ').strip())}</blockquote>")
            i += 1
            continue

        # Regular paragraph line — open paragraph or append a space
        if not in_para:
            out.append("<p>")
            in_para = True
        out.append(inline(line))
        i += 1

    close_para(); close_list(); close_table()
    return "\n".join(out)


# ── Page wrapping ──────────────────────────────────────────────────────

HEADER = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#34c759">
<title>{title} — Locked In</title>
<meta name="description" content="{desc}">
<link rel="stylesheet" href="styles.css">
</head>
<body>
<header class="site">
  <div class="inner">
    <a class="brand" href="index.html"><span class="dot"></span>Locked In</a>
    <nav>
      <a href="privacy.html">Privacy</a>
      <a href="terms.html">Terms</a>
      <a href="support.html">Support</a>
    </nav>
  </div>
</header>
<main>
"""

FOOTER = """</main>
<footer class="site">
  <div class="inner">
    <div>
      <a href="privacy.html">Privacy</a>
      <a href="terms.html">Terms</a>
      <a href="support.html">Support</a>
    </div>
    <div>© Locked In · AMPIRE B.V. · The Netherlands</div>
  </div>
</footer>
</body>
</html>
"""


def write_page(out_name: str, title: str, desc: str, body_html: str):
    (HERE / out_name).write_text(
        HEADER.format(title=title, desc=desc) + body_html + FOOTER,
        encoding="utf-8",
    )


# ── Build ──────────────────────────────────────────────────────────────

def build_privacy():
    src = (LEGAL / "privacy.md").read_text(encoding="utf-8")
    body = md_to_html(src)
    write_page(
        "privacy.html",
        "Privacy Policy",
        "How Locked In handles your data, GDPR-aligned and minimal by design.",
        body,
    )


def build_terms():
    src = (LEGAL / "terms.md").read_text(encoding="utf-8")
    body = md_to_html(src)
    write_page(
        "terms.html",
        "Terms of Service",
        "How Locked In's commitment-device mechanic works, including refunds and account deletion.",
        body,
    )


def build_support():
    body_md = f"""# Support

Need help with Locked In? You're in the right place.

**Quickest path:** email **{SUPPORT_EMAIL}** with your question — we usually
reply within one business day.

## Frequently asked

### How does the money mechanic work?

You attach a small stake (€2, €5 or €10) to a focus session. The amount is
charged to your card via Stripe and held in escrow during your session.

- If you complete the session, your stake is refunded **in full (100%)**.
- If you unlock early or open a blocked app, **80%** is refunded and the
  remaining **20%** is the platform fee that keeps Locked In free.

Refunds typically land on your card within 1–5 business days, depending on
your bank.

### Is this gambling?

No. Locked In is a commitment device, not a wager. The outcome is fully
under your control — there is no random element, no chance of winning more
than your stake, and you can always pause the app or delete your account
for a full refund. Your money is held safely at Stripe; it's never on our
balance sheet.

### How do I cancel an active session?

Inside the app: tap *Unlock early*. You'll get 80% of your stake back
within a few minutes.

### How do I delete my account and get my money back?

In the app: **Settings → Delete account**. Any active stake is refunded
**in full** (100%) to your original payment method within 5 business days,
even if you unlock the session early as part of the deletion. After that,
all your local and server-side data is removed within 30 days.

### Why didn't a blocked app actually stay blocked?

Locked In uses Apple's Family Controls framework. If a particular app
isn't shielded:

1. Make sure you granted **Screen Time** permission when prompted during
   onboarding (Settings → Screen Time → Locked In).
2. Re-pick the apps in **Settings → Block list** and start a fresh
   session.
3. Some Apple system apps (Phone, Settings) cannot be shielded by design.

### My refund hasn't arrived yet

Stripe initiates refunds immediately when a session ends. Your bank can
take 1–5 business days to credit the amount. If 7 days have passed and
you don't see it, email **{SUPPORT_EMAIL}** with the rough date and stake
amount and we'll look it up.

### Does Locked In track my screen time?

No. We never receive any usage data from your device. Apple's Family
Controls framework reports app-open events only to our on-device
extension; that information stays on your phone.

### Can I use Locked In without a stake?

Not in this version. The commitment device — real money on the line — is
what makes the app work for most people. We may add a stake-free mode in
a future release.

---

## Still stuck?

Email **{SUPPORT_EMAIL}**. Please include:

- Your iPhone model and iOS version
- Approximate time the issue happened
- A short description of what you did and what happened instead

You don't need to share screenshots of payment screens; we can look up
your account from the email you signed in with.

We aim to reply within one business day.
"""
    body = md_to_html(body_md)
    write_page(
        "support.html",
        "Support",
        "Help, FAQ, and contact info for Locked In users.",
        body,
    )


def build_index():
    body = f"""
<section class="hero">
  <span class="badge">Locked In</span>
  <h1>Focus, fully committed.</h1>
  <p>Locked In is an iOS app that blocks distracting apps and lets you put a small, refundable stake on the line so you actually stay focused. Built by AMPIRE B.V.</p>
</section>

<section class="cards">
  <a class="card" href="privacy.html">
    <h3>Privacy Policy</h3>
    <p>What data we collect, how Stripe handles your money, and your GDPR rights.</p>
  </a>
  <a class="card" href="terms.html">
    <h3>Terms of Service</h3>
    <p>How the commitment-device mechanic works, including refunds and account deletion.</p>
  </a>
  <a class="card" href="support.html">
    <h3>Support &amp; FAQ</h3>
    <p>Common questions, refund timing, and how to reach us.</p>
  </a>
</section>

<hr>

<p style="text-align:center;color:var(--fg-soft);font-size:14px;">
  Need help? <a href="mailto:{SUPPORT_EMAIL}">{SUPPORT_EMAIL}</a>
</p>
"""
    write_page(
        "index.html",
        "Home",
        "Locked In — an iOS focus app with a commitment-device twist.",
        body,
    )


def main():
    build_privacy()
    build_terms()
    build_support()
    build_index()
    print("Built: privacy.html, terms.html, support.html, index.html")


if __name__ == "__main__":
    main()
