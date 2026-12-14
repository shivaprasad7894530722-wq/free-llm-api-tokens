#!/usr/bin/env python3
"""Generate static pages, sitemap, robots.txt, _headers, ads.txt, llms.txt, llms-full.txt, og.png, the IndexNow key file, the What's new page, the RSS feed and per-model pages.

Run from the repo root (or any cwd; paths are relative to this file):

    python3 build_site.py

Called automatically by update.py after a data.json change, and by deploy.sh
before a commit, so sitemap lastmod, the "best free LLM APIs" tables,
provider fact boxes, the crawlable home-page list, JSON-LD dates and llms.txt stay in sync with data.json.

Do not invent quotas, prices or endpoints: generated figures come only from
data.json. Guide prose may use {{placeholders}} that are filled from the same
file.
"""
from __future__ import annotations

import datetime as dt
import html
import io
import json
import re
import subprocess
import sys
from email.utils import format_datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageFilter

import site_features

HERE = Path(__file__).resolve().parent

def asset_version() -> str:
    try:
        return subprocess.check_output(
            ["git", "-C", str(HERE), "rev-parse", "--short", "HEAD"],
            text=True,
        ).strip()
    except Exception:
        return "dev"

SITE = "https://freellmapi.link"
NAME = "Free LLM API Tokens Tracker"
SHORT = "Free LLM API Tokens"
CONTACT_EMAIL = "hello@lumiono.com"
UTC = dt.timezone.utc

# Google Analytics 4 is live on every generated page.
GA4_ID = "G-60M3MTCPVQ"
# AdSense remains a commented placeholder until the account is approved.
ADSENSE_PLACEHOLDER = "ca-pub-XXXXXXXXXXXXXXXX"
ADS_TXT_PUB_PLACEHOLDER = "pub-XXXXXXXXXXXXXXXX"

# Stable IndexNow key. Served at /<key>.txt (the file body is the key itself).
INDEXNOW_KEY = "8ba0054ef7ffc7621e5321a380b67bb8"
OG_IMAGE_PATH = "/og.png"
OG_IMAGE_URL = SITE + OG_IMAGE_PATH
OG_IMAGE_WIDTH = 1200
OG_IMAGE_HEIGHT = 630

# Applied via Cloudflare Pages `_headers` and also by the `_worker.js` deploy
# path in build_cf_deploy.py (that worker is what currently serves the site).
CSP = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' https://www.googletagmanager.com https://www.google-analytics.com; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com; "
    "img-src 'self' data: https://www.google-analytics.com https://www.googletagmanager.com https://*.google-analytics.com; "
    "connect-src 'self' https://www.google-analytics.com https://region1.google-analytics.com https://*.google-analytics.com https://*.analytics.google.com https://www.googletagmanager.com https://*.googletagmanager.com; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "form-action 'self'; "
    "object-src 'none'; "
    "upgrade-insecure-requests"
)
DATA_USE_HEADER = (
    "Personal and research use only; no bulk commercial reuse without permission. "
    "See https://freellmapi.link/terms"
)
HEADERS_FILE = f"""/*
  Strict-Transport-Security: max-age=31536000; includeSubDomains
  X-Content-Type-Options: nosniff
  X-Frame-Options: DENY
  Referrer-Policy: strict-origin-when-cross-origin
  Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=(), usb=()
  Content-Security-Policy: {CSP}

/data.json
  X-Content-Usage: {DATA_USE_HEADER}

/schema.json
  X-Content-Usage: {DATA_USE_HEADER}

/feed.xml
  Content-Type: application/rss+xml; charset=utf-8

/changes.json
  X-Content-Usage: {DATA_USE_HEADER}
"""


NAV = [
    ("/", "Tracker"),
    ("/new", "What's new"),
    ("/models", "Models"),
    ("/guides/", "Guides"),
    ("/about", "About"),
    ("/contact", "Contact"),
]
FOOTER = [
    ("/", "Tracker"),
    ("/new", "What's new"),
    ("/models", "Models"),
    ("/guides/", "Guides"),
    ("/about", "About"),
    ("/contact", "Contact"),
    ("/privacy", "Privacy"),
    ("/terms", "Terms"),
    ("/feed.xml", "RSS"),
    ("/data.json", "data.json"),
    ("/schema.json", "schema.json"),
]

# Filled at the start of each build() from git history and data.json.
CHANGES: dict = {}
MODEL_PAGES: list = []
MODEL_SKIPPED: list = []
MODELS_BY_PROVIDER: dict = {}


def load_data():
    return json.loads((HERE / "data.json").read_text(encoding="utf-8"))


def is_dropped(s: dict) -> bool:
    a = (s.get("free_allowance") or "").strip()
    return bool(re.match(r"^(DROPPED|None|No free( cloud)? tier)\b", a, re.I))


MEDIA_TYPES = ("llm", "image", "video", "voice")


def media_tags(s: dict) -> set[str]:
    """Return the media tags for a row. Omitted media defaults to llm.
    Legacy value 'both' means llm+video."""
    raw = (s.get("media") or "llm").strip().lower()
    if not raw:
        return {"llm"}
    if raw == "both":
        return {"llm", "video"}
    parts = {p.strip() for p in raw.replace(",", "+").split("+") if p.strip()}
    tags = {p for p in parts if p in MEDIA_TYPES}
    return tags or {"llm"}


def media_of(s: dict) -> str:
    tags = media_tags(s)
    if tags == {"llm", "video"}:
        return "both"
    if len(tags) == 1:
        return next(iter(tags))
    return "+".join(k for k in MEDIA_TYPES if k in tags)


def has_media(s: dict, kind: str) -> bool:
    return kind in media_tags(s)


def is_video_only(s: dict) -> bool:
    tags = media_tags(s)
    return tags == {"video"} or (has_media(s, "video") and "llm" not in tags and len(tags) == 1)


def is_llm_row(s: dict) -> bool:
    """Rows that belong in default LLM catalogue counts (excludes image/video/voice-only)."""
    return "llm" in media_tags(s)


def catalogue_sites(data: dict) -> list:
    """LLM catalogue rows (excludes image-, video- and voice-only entries from default counts)."""
    return [s for s in data.get("sites") or [] if is_llm_row(s)]


def published(v) -> str:
    if v is None or v == "" or str(v).strip().lower() == "unspecified":
        return "Not published"
    return str(v)


def fmt_date(d: str) -> str:
    if not d:
        return "—"
    y, m, dd = d.split("-")
    return dt.date(int(y), int(m), int(dd)).strftime("%-d %b %Y")


def fmt_utc(iso: str) -> str:
    try:
        d = dt.datetime.fromisoformat(iso)
    except Exception:
        return iso
    if d.tzinfo is None:
        d = d.replace(tzinfo=UTC)
    return d.astimezone(UTC).strftime("%-d %b %Y, %H:%M") + " UTC"


def fmt_num(n) -> str:
    if n is None:
        return "Not published"
    return f"{int(n):,}"


def a_or_an(name: str) -> str:
    return "an" if (name or "")[:1].lower() in "aeiou" else "a"


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def attr_esc(s) -> str:
    return html.escape(str(s), quote=True)


# --- markdown -------------------------------------------------------------

_INLINE = [
    (re.compile(r"`([^`]+)`"), lambda m: f"<code>{esc(m.group(1))}</code>"),
    (re.compile(r"\[([^\]]+)\]\(([^)]+)\)"), lambda m: f'<a href="{attr_esc(m.group(2))}">{esc(m.group(1))}</a>'),
    (re.compile(r"\*\*([^*]+)\*\*"), lambda m: f"<strong>{esc(m.group(1))}</strong>"),
    (re.compile(r"(?<!\*)\*([^*]+)\*(?!\*)"), lambda m: f"<em>{esc(m.group(1))}</em>"),
]


def inline(text: str) -> str:
    # Protect already-escaped or raw HTML placeholders first? Placeholders should
    # already be substituted to HTML or plain text before md_to_html.
    # Handle inline in a single pass with a placeholder for code already done.
    parts = []
    pos = 0
    token_re = re.compile(
        r"`([^`]+)`|\[([^\]]+)\]\(([^)]+)\)|\*\*([^*]+)\*\*|(?<!\*)\*([^*]+)\*(?!\*)"
    )
    for m in token_re.finditer(text):
        parts.append(esc(text[pos:m.start()]))
        if m.group(1) is not None:
            parts.append(f"<code>{esc(m.group(1))}</code>")
        elif m.group(2) is not None:
            parts.append(f'<a href="{attr_esc(m.group(3))}">{esc(m.group(2))}</a>')
        elif m.group(4) is not None:
            parts.append(f"<strong>{esc(m.group(4))}</strong>")
        else:
            parts.append(f"<em>{esc(m.group(5))}</em>")
        pos = m.end()
    parts.append(esc(text[pos:]))
    return "".join(parts)


def md_to_html(src: str) -> str:
    lines = src.replace("\r\n", "\n").split("\n")
    out = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            lang = line[3:].strip()
            buf = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                buf.append(lines[i])
                i += 1
            code = "\n".join(buf)
            out.append(
                '<div class="snippet"><button type="button" class="copy copy-snip" data-c="'
                + attr_esc(code)
                + '">Copy</button><pre>'
                + esc(code)
                + "</pre></div>"
            )
            i += 1
            continue
        if re.match(r"^---+\s*$", line):
            out.append("<hr>")
            i += 1
            continue
        if line.startswith("> "):
            buf = [line[2:]]
            i += 1
            while i < len(lines) and lines[i].startswith("> "):
                buf.append(lines[i][2:])
                i += 1
            out.append("<blockquote><p>" + "<br>".join(inline(x) for x in buf) + "</p></blockquote>")
            continue
        if line.startswith("|") and i + 1 < len(lines) and re.match(r"^\|?\s*-+", lines[i + 1]):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append(lines[i])
                i += 1
            out.append(_table(rows))
            continue
        if re.match(r"^#{1,3} ", line):
            level = len(line) - len(line.lstrip("#"))
            text = line[level + 1 :].strip()
            hid = slugify(re.sub(r"[*_`]", "", text))
            out.append(f'<h{level} id="{attr_esc(hid)}">{inline(text)}</h{level}>')
            i += 1
            continue
        if re.match(r"^[-*] ", line) or re.match(r"^\d+\. ", line):
            ordered = bool(re.match(r"^\d+\. ", line))
            tag = "ol" if ordered else "ul"
            items = []
            while i < len(lines) and (
                (ordered and re.match(r"^\d+\. ", lines[i]))
                or (not ordered and re.match(r"^[-*] ", lines[i]))
            ):
                item = re.sub(r"^([-*] |\d+\. )", "", lines[i])
                items.append("<li>" + inline(item) + "</li>")
                i += 1
            out.append(f"<{tag}>" + "".join(items) + f"</{tag}>")
            continue
        if line.strip() == "":
            i += 1
            continue
        if re.match(r"^\{\{[A-Za-z0-9_]+\}\}$", line.strip()):
            out.append(line.strip())
            i += 1
            continue
        if line.startswith('<') and not line.startswith("<http"):
            # raw HTML block (injected tables, fact boxes)
            buf = [line]
            i += 1
            # keep raw until a blank line if it looks like an open tag block
            while i < len(lines) and lines[i].strip() != "" and (
                lines[i].startswith("<") or lines[i].startswith("  ") or buf[-1].strip() and not buf[-1].rstrip().endswith(">")
            ):
                buf.append(lines[i])
                i += 1
            # simpler: if line is raw HTML, consume until blank
            while i < len(lines) and lines[i].strip() != "" and not lines[i].startswith("#") and not lines[i].startswith("```"):
                if lines[i].startswith("|") or re.match(r"^[-*] ", lines[i]) or re.match(r"^\d+\. ", lines[i]):
                    break
                if lines[i].startswith("<") or "<" in "".join(buf):
                    buf.append(lines[i])
                    i += 1
                    continue
                break
            out.append("\n".join(buf))
            continue
        # paragraph: join wrapped text
        buf = [line]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(r"^#{1,3} ", lines[i]) and not lines[i].startswith("```") and not lines[i].startswith("|") and not re.match(r"^[-*] ", lines[i]) and not re.match(r"^\d+\. ", lines[i]) and not lines[i].startswith("> ") and not re.match(r"^---+\s*$", lines[i]):
            buf.append(lines[i])
            i += 1
        out.append("<p>" + inline(" ".join(x.strip() for x in buf)) + "</p>")
    return "\n".join(out)


def _table(rows):
    def cells(row):
        parts = [c.strip() for c in row.strip().strip("|").split("|")]
        return parts
    body = rows[:]
    # drop separator
    if len(body) > 1 and re.match(r"^\|?\s*-+", body[1]):
        header = cells(body[0])
        body = body[2:]
        thead = "<thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in header) + "</tr></thead>"
    else:
        thead = ""
    trs = []
    for r in body:
        if re.match(r"^\|?\s*-+", r):
            continue
        trs.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in cells(r)) + "</tr>")
    return "<table>" + thead + "<tbody>" + "".join(trs) + "</tbody></table>"


def slugify(text: str) -> str:
    text = text.lower()
    text = re.sub(r"&[a-z]+;", " ", text)
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text or "section"


def parse_frontmatter(raw: str) -> tuple[dict, str]:
    if not raw.startswith("---\n"):
        return {}, raw
    end = raw.find("\n---\n", 4)
    if end < 0:
        return {}, raw
    meta = {}
    for line in raw[4:end].split("\n"):
        if not line.strip() or line.strip().startswith("#") or ":" not in line:
            continue
        k, v = line.split(":", 1)
        meta[k.strip()] = v.strip().strip('"').strip("'")
    return meta, raw[end + 5 :]


# --- data helpers ---------------------------------------------------------

def oai_label(s):
    v = s.get("openai_compatible")
    return {"yes": "Yes", "no": "No", "partial": "Partial"}.get(v, "Not published")


def sites_by_id(data):
    return {s["id"]: s for s in data["sites"]}


def factbox(s: dict) -> str:
    rows = [
        ("Official site", f'<a href="{attr_esc(s["url"])}" rel="noopener">Visit {esc(s["name"])}</a>'),
        ("Category", "Official provider" if s.get("category") == "official" else "Gateway"),
        ("OpenAI compatible", esc(oai_label(s))),
        ("Free allowance", esc(published(s.get("free_allowance")))),
        ("Tokens per day", esc(fmt_num(s.get("tokens_per_day")))),
        ("Rate limits", esc(published(s.get("limits")))),
        ("Card required", esc(published(s.get("card_required")))),
        ("Phone required", esc(published(phone_of(s)))),
        ("Offer type", esc(free_type_label(s.get("free_type")))),
        ("Free-tier data used for training", esc(published(data_training_of(s)))),
        ("Base URL", esc(published(s.get("base_url"))) if not has_base(s) else f"<code>{esc(s['base_url'])}</code>"),
        ("Relay warning", "Yes — treat as a relay or reseller" if s.get("relay_risk") else "No"),
        ("Source", f'<a href="{attr_esc(s["url"])}" rel="noopener">Official page</a>'),
        ("First listed", esc(fmt_date(s.get("first_reported")))),
        ("Last verified", esc(fmt_date(s.get("last_updated")))),
    ]
    if s.get("notes"):
        rows.append(("Notes", esc(s["notes"])))
    html_rows = "".join(f"<tr><th>{k}</th><td>{v}</td></tr>" for k, v in rows)
    return (
        f'<div class="callout"><strong>Snapshot from this tracker</strong>'
        f"Figures below are copied from our <a href=\"/\">provider list</a> "
        f"(entry last updated {esc(fmt_date(s.get('last_updated')))}). "
        f"They change often — confirm on the official site before you rely on them.</div>"
        f"<table>{html_rows}</table>"
    )


def has_base(s) -> bool:
    return bool(s.get("base_url")) and str(s.get("base_url")).strip().lower() != "unspecified"


def flag_value(v) -> str:
    if v is None or str(v).strip() == "":
        return "Unspecified"
    return str(v).strip()


def is_unspecified(v) -> bool:
    return flag_value(v).lower() in {"unspecified", "none"}


def free_type_of(s: dict) -> str:
    return flag_value(s.get("free_type")).lower()


FREE_TYPE_LABELS = {
    "ongoing": "Free forever",
    "trial": "Free credit",
    "with_paid": "Free with paid plan",
}


def free_type_label(v) -> str:
    key = flag_value(v).lower()
    if key in {"unspecified", "none", ""}:
        return "Not published"
    return FREE_TYPE_LABELS.get(key, published(v))


def tint_class(ft: str) -> str:
    return {"ongoing": "tint-forever", "trial": "tint-credit", "with_paid": "tint-paid"}.get(ft or "", "")


def free_type_badge(ft: str) -> str:
    if ft == "trial":
        return '<span class="b trial">Free credit</span>'
    if ft == "ongoing":
        return '<span class="b ongoing">Free forever</span>'
    if ft == "with_paid":
        return '<span class="b withpaid">Free with paid plan</span>'
    return ""


def phone_of(s: dict) -> str:
    return flag_value(s.get("phone_required"))


def data_training_of(s: dict) -> str:
    return flag_value(s.get("data_training"))


def starter_code(s: dict) -> str:
    """Short Python starter. Only for OpenAI-compatible entries with a published base URL."""
    if s.get("openai_compatible") != "yes" or not has_base(s):
        return ""
    base = s["base_url"]
    if not str(base).startswith("http") or "{" in str(base):
        return ""
    return (
        "import os\n"
        "from openai import OpenAI\n\n"
        "client = OpenAI(\n"
        "    api_key=os.environ[\"API_KEY\"],\n"
        f"    base_url=\"{base}\",\n"
        ")\n\n"
        "resp = client.chat.completions.create(\n"
        "    model=\"MODEL_ID\",  # copy the model id from the provider's docs\n"
        "    messages=[{\"role\": \"user\", \"content\": \"Hello\"}],\n"
        ")\n"
        "print(resp.choices[0].message.content)\n"
    )



def curl_code(s: dict) -> str:
    """Sample curl for OpenAI-compatible entries with a published base URL. Model id is a placeholder."""
    if s.get("openai_compatible") != "yes" or not has_base(s):
        return ""
    base = str(s["base_url"])
    if not base.startswith("http") or "{" in base:
        return ""
    url = base.rstrip("/") + "/chat/completions"
    return (
        f"curl {url} \\\n"
        '  -H "Authorization: Bearer $API_KEY" \\\n'
        '  -H "Content-Type: application/json" \\\n'
        """  -d '{"model":"MODEL_ID","messages":[{"role":"user","content":"Hello"}]}'\n"""
    )


def media_icons_html(s: dict) -> str:
    tags = set(media_tags(s))
    if (s.get("image_models") or "").strip():
        tags.add("image")
    if (s.get("video_models") or "").strip():
        tags.add("video")
    if (s.get("voice_models") or "").strip():
        tags.add("voice")
    icons = []
    svgs = {
        "llm": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M4 6h16v10H8l-4 4V6z"/></svg>',
        "image": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="4" y="5" width="16" height="14" rx="2"/><circle cx="9" cy="10" r="1.5"/><path d="m8 16 3-3 3 3 3-4 3 4"/></svg>',
        "video": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="3" y="6" width="14" height="12" rx="2"/><path d="m17 10 4-2v8l-4-2z"/></svg>',
        "voice": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M12 4v16M8 8v8M16 8v8M4 11v2M20 11v2"/></svg>',
    }
    labels = {"llm": "LLM", "image": "Image", "video": "Video", "voice": "Voice"}
    for kind in ("llm", "image", "video", "voice"):
        if kind in tags:
            icons.append(f'<span class="media-ico" title="{labels[kind]}">{svgs[kind]}{labels[kind]}</span>')
    return f'<div class="media-icos">{"".join(icons)}</div>' if icons else ""


def media_models_html(s: dict) -> str:
    parts = []
    for label, key in (("Image models", "image_models"), ("Video models", "video_models"), ("Voice models", "voice_models")):
        v = s.get(key)
        if v and str(v).strip():
            parts.append(f'<div class="extra"><dt>{label}</dt><dd>{esc(v)}</dd></div>')
    return "".join(parts)


def sponsor_slot_html() -> str:
    return (
        '<article class="card sponsor-slot reveal is-in">'
        '<p class="sponsor-kicker">Sponsored slot</p>'
        "<h2>Sponsor this spot</h2>"
        "<p>A placeholder for a future listing. No sponsor is shown here yet.</p>"
        '<a href="/contact">Contact us</a>'
        "</article>"
    )


def new_this_week_sites(data: dict) -> list:
    raw = data.get("last_updated") or ""
    try:
        end = dt.datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return []
    start = (end - dt.timedelta(days=7)).date().isoformat()
    items = [
        s
        for s in data.get("sites") or []
        if not is_dropped(s) and (s.get("first_reported") or "").strip() >= start
    ]
    items.sort(key=lambda s: (s.get("first_reported") or "", s["name"]), reverse=True)
    return items


def recent_additions(data: dict, limit: int = 6) -> list:
    items = [
        s
        for s in data.get("sites") or []
        if not is_dropped(s) and (s.get("first_reported") or "").strip()
    ]
    items.sort(key=lambda s: (s.get("first_reported") or "", s["name"]), reverse=True)
    return items[:limit]


def new_this_week_html(data: dict) -> str:
    items = new_this_week_sites(data)
    if items:
        title = "New this week"
        recent = False
    else:
        items = recent_additions(data, 6)
        title = "Recently added"
        recent = True
    if not items:
        return ""
    cards = []
    for s in items:
        ft = free_type_badge(free_type_of(s))
        tint = tint_class(free_type_of(s))
        cards.append(
            f'<a class="new-week-card{(" " + tint) if tint else ""}" href="#{attr_esc(provider_anchor(s))}">'
            f'<b>{esc(s["name"])}</b>{ft}'
            f'<span>Added {esc(fmt_date(s.get("first_reported")))}</span></a>'
        )
    badge = "New" if not recent else "Recent"
    return (
        f'<section class="wrap new-week" id="new-this-week" data-mode="{"week" if not recent else "recent"}" aria-labelledby="new-week-title">'
        f'<div class="new-week-head"><span class="new-week-badge">{badge}</span>'
        f'<h2 id="new-week-title">{esc(title)}</h2>'
        f'<span class="new-week-count">{len(items)}</span></div>'
        f'<div class="new-week-track">{"".join(cards)}</div>'
        "</section>"
    )


def write_schema_json() -> str:
    """JSON Schema for data.json. Optional fields may be omitted or set to Unspecified."""
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"{SITE}/schema.json",
        "title": "Free LLM API Tokens tracker dataset",
        "description": (
            "Catalogue of free and free-tier LLM API providers. Quotas, prices and "
            "endpoints come only from each provider's own public pages. Use "
            '"Not published" or Unspecified when official pages do not give a figure; never invent one.'
        ),
        "type": "object",
        "required": ["schema_version", "last_updated", "sites"],
        "additionalProperties": True,
        "properties": {
            "schema_version": {"type": "integer", "minimum": 1},
            "data_use": {"type": "string"},
            "last_updated": {"type": "string", "description": "ISO-8601 timestamp in UTC."},
            "changelog": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["date", "items"],
                    "properties": {
                        "date": {"type": "string"},
                        "items": {"type": "array", "items": {"type": "string"}},
                    },
                },
            },
            "sites": {
                "type": "array",
                "items": {"$ref": "#/$defs/provider"},
            },
        },
        "$defs": {
            "publishedString": {
                "description": "Official text, or Unspecified / null when not published.",
                "type": ["string", "null"],
            },
            "yesNoPartial": {
                "anyOf": [
                    {"type": "string", "enum": ["yes", "no", "partial", "Unspecified"]},
                    {"type": "null"},
                ]
            },
            "yesNo": {
                "type": "string",
                "enum": ["Yes", "No", "Unspecified"],
            },
            "provider": {
                "type": "object",
                "required": [
                    "id", "name", "url", "openai_compatible", "base_url",
                    "free_allowance", "tokens_per_day", "limits", "card_required",
                    "notes", "relay_risk", "category", "first_reported", "last_updated",
                ],
                "additionalProperties": True,
                "properties": {
                    "id": {"type": "string"},
                    "name": {"type": "string"},
                    "url": {"type": "string", "description": "Official docs or pricing page used as the source."},
                    "openai_compatible": {"$ref": "#/$defs/yesNoPartial"},
                    "base_url": {"$ref": "#/$defs/publishedString"},
                    "free_allowance": {"$ref": "#/$defs/publishedString"},
                    "tokens_per_day": {"type": ["integer", "null"], "minimum": 0},
                    "limits": {"$ref": "#/$defs/publishedString"},
                    "card_required": {"$ref": "#/$defs/publishedString"},
                    "notes": {"type": "string"},
                    "relay_risk": {"type": "boolean"},
                    "category": {"type": "string", "enum": ["official", "gateway"]},
                    "first_reported": {"type": "string"},
                    "last_updated": {"type": "string", "description": "Date this entry was last checked against official pages."},
                    "free_type": {
                        "type": "string",
                        "enum": ["ongoing", "trial", "with_paid", "Unspecified"],
                        "description": "ongoing = Free forever (renewing free tier); trial = Free credit (one-time or time-limited); with_paid = Free with paid plan. Unspecified if official pages are unclear.",
                    },
                    "phone_required": {"$ref": "#/$defs/yesNo"},
                    "data_training": {
                        "$ref": "#/$defs/yesNo",
                        "description": "Whether official pages say free-tier prompts may be used for training. Unspecified if they do not say.",
                    },
                    "media": {
                        "type": "string",
                        "description": (
                            "One or more of llm, image, video, voice, joined with '+'. "
                            "llm is the default when omitted. Legacy 'both' means llm+video. "
                            "Rows without llm (image-, video- or voice-only) are hidden from default LLM catalogue counts."
                        ),
                    },
                    "video_models": {
                        "type": "string",
                        "description": "Official video generation model names usable on the recorded free offer, when published.",
                    },
                    "image_models": {
                        "type": "string",
                        "description": "Official image generation model names usable on the recorded free offer, when published.",
                    },
                    "voice_models": {
                        "type": "string",
                        "description": "Official speech (TTS, STT or voice cloning) model names usable on the recorded free offer, when published.",
                    },
                },
            },
        },
    }
    return json.dumps(schema, indent=2, ensure_ascii=False) + "\n"


def snippets_for(s: dict) -> str:
    if not has_base(s):
        return (
            '<p>This provider has not published a base URL in our list, so we do not invent one. '
            "Copy the endpoint from their official docs after you sign up.</p>"
        )
    base = s["base_url"]
    py = (
        "import os\n"
        "from openai import OpenAI\n\n"
        "client = OpenAI(\n"
        "    api_key=os.environ[\"API_KEY\"],\n"
        f"    base_url=\"{base}\",\n"
        ")\n\n"
        "resp = client.chat.completions.create(\n"
        "    model=\"MODEL_ID\",  # copy the model id from the provider's docs\n"
        "    messages=[{\"role\": \"user\", \"content\": \"Hello\"}],\n"
        ")\n"
        "print(resp.choices[0].message.content)\n"
    )
    js = (
        "import OpenAI from \"openai\";\n\n"
        "const client = new OpenAI({\n"
        "  apiKey: process.env.API_KEY,\n"
        f"  baseURL: \"{base}\",\n"
        "});\n\n"
        "const resp = await client.chat.completions.create({\n"
        "  model: \"MODEL_ID\", // copy the model id from the provider's docs\n"
        "  messages: [{ role: \"user\", content: \"Hello\" }],\n"
        "});\n"
        "console.log(resp.choices[0].message.content);\n"
    )
    curl = (
        f'curl https://HOST/chat/completions \\\n'
        f"  -H \"Authorization: Bearer $API_KEY\" \\\n"
        f"  -H \"Content-Type: application/json\" \\\n"
        f"  -d '{{\"model\":\"MODEL_ID\",\"messages\":[{{\"role\":\"user\",\"content\":\"Hello\"}}]}}'\n"
    )
    # Use the published base for curl when it looks like a full URL without placeholders
    if base.startswith("http") and "{" not in base:
        curl_url = base.rstrip("/") + "/chat/completions"
        curl = (
            f"curl {curl_url} \\\n"
            "  -H \"Authorization: Bearer $API_KEY\" \\\n"
            "  -H \"Content-Type: application/json\" \\\n"
            "  -d '{\"model\":\"MODEL_ID\",\"messages\":[{\"role\":\"user\",\"content\":\"Hello\"}]}'\n"
        )
    else:
        curl = (
            "# Replace the URL with the provider's published base URL, then append /chat/completions\n"
            f"# Base URL in our list: {base}\n"
            "curl \"$BASE_URL/chat/completions\" \\\n"
            "  -H \"Authorization: Bearer $API_KEY\" \\\n"
            "  -H \"Content-Type: application/json\" \\\n"
            "  -d '{\"model\":\"MODEL_ID\",\"messages\":[{\"role\":\"user\",\"content\":\"Hello\"}]}'\n"
        )
    def block(code):
        return (
            '<div class="snippet"><button type="button" class="copy copy-snip" data-c="'
            + attr_esc(code)
            + '">Copy</button><pre>'
            + esc(code)
            + "</pre></div>"
        )
    return (
        "<h3>Python</h3>"
        + block(py)
        + "<h3>JavaScript</h3>"
        + block(js)
        + "<h3>curl</h3>"
        + block(curl)
        + "<p>The <code>MODEL_ID</code> string is not guessed here. Copy it from the provider’s "
        "dashboard or official model list, because catalogues change.</p>"
    )


def provider_placeholders(s: dict, data: dict) -> dict:
    return {
        "name": s["name"],
        "url": s["url"],
        "id": s["id"],
        "free_allowance": published(s.get("free_allowance")),
        "tokens_per_day": fmt_num(s.get("tokens_per_day")),
        "limits": published(s.get("limits")),
        "card_required": published(s.get("card_required")),
        "base_url": published(s.get("base_url")),
        "notes": s.get("notes") or "None recorded in our list.",
        "openai_compatible": oai_label(s),
        "category": "official provider" if s.get("category") == "official" else "gateway",
        "relay": "yes" if s.get("relay_risk") else "no",
        "first_reported": fmt_date(s.get("first_reported")),
        "entry_updated": fmt_date(s.get("last_updated")),
        "list_updated": fmt_utc(data["last_updated"]),
        "FACTBOX": factbox(s),
        "SNIPPETS": snippets_for(s),
    }


HTML_PLACEHOLDERS = {
    "FACTBOX", "SNIPPETS", "STATS", "TABLE_TPD", "TABLE_OFFICIAL",
    "TABLE_NO_CARD_OAI", "TABLE_ENDED",
}

def fill(text: str, mapping: dict, *, html_keys=None) -> str:
    """Replace {{KEY}} tokens. If html_keys is a set, only those keys (or its
    complement when using defer=True) are applied. Values that are HTML must be
    filled *after* Markdown conversion so newlines inside <pre> do not split tags.
    """
    def repl(m):
        key = m.group(1)
        if key not in mapping:
            raise SystemExit(f"unknown placeholder {{{{{key}}}}}")
        if html_keys is not None and key not in html_keys:
            return m.group(0)
        return str(mapping[key])
    return re.sub(r"\{\{([A-Za-z0-9_]+)\}\}", repl, text)


def table_rows(sites, cols):
    # cols: list of (header, fn)
    thead = "<thead><tr>" + "".join(f"<th>{esc(h)}</th>" for h, _ in cols) + "</tr></thead>"
    body = []
    for s in sites:
        tds = "".join(f"<td>{fn(s)}</td>" for _, fn in cols)
        body.append(f"<tr>{tds}</tr>")
    return f"<table>{thead}<tbody>{''.join(body)}</tbody></table>"


def name_link(s):
    return f'<a href="{attr_esc(s["url"])}" rel="noopener">{esc(s["name"])}</a>'


def generated_tables(data: dict) -> dict:
    cat = catalogue_sites(data)
    active = [s for s in cat if not is_dropped(s)]
    dropped = [s for s in cat if is_dropped(s)]
    official = [s for s in active if s.get("category") == "official"]
    gateways = [s for s in active if s.get("category") != "official"]
    with_tpd = sorted(
        [s for s in active if s.get("tokens_per_day")],
        key=lambda s: (-s["tokens_per_day"], s["name"]),
    )
    oai_yes = [s for s in active if s.get("openai_compatible") == "yes"]

    def no_card(s):
        c = (s.get("card_required") or "").strip().lower()
        if not c or c == "unspecified" or c == "yes" or c == "top-up" or c.startswith("yes "):
            return False
        return bool(re.match(r"^(no\b|no card)", s["card_required"].strip(), re.I))

    nocard_oai = [s for s in oai_yes if no_card(s) and not s.get("relay_risk")]

    cols_full = [
        ("Provider", name_link),
        ("OpenAI compatible", lambda s: esc(oai_label(s))),
        ("Free allowance", lambda s: esc(published(s.get("free_allowance")))),
        ("Tokens/day", lambda s: esc(fmt_num(s.get("tokens_per_day")))),
        ("Card", lambda s: esc(published(s.get("card_required")))),
        ("Relay warning", lambda s: "Yes" if s.get("relay_risk") else "No"),
    ]
    cols_official = [
        ("Provider", name_link),
        ("Free allowance", lambda s: esc(published(s.get("free_allowance")))),
        ("Tokens/day", lambda s: esc(fmt_num(s.get("tokens_per_day")))),
        ("Limits", lambda s: esc(published(s.get("limits")))),
        ("Card", lambda s: esc(published(s.get("card_required")))),
        ("Base URL", lambda s: f"<code>{esc(s['base_url'])}</code>" if has_base(s) else "Not published"),
    ]

    stats = (
        f"<p>As of {esc(fmt_utc(data['last_updated']))} this tracker lists "
        f"<strong>{len(cat)}</strong> providers: <strong>{len(active)}</strong> with an "
        f"active free offer in our data, and <strong>{len(dropped)}</strong> ended offers. "
        f"Of the active list, <strong>{len(official)}</strong> are marked official, "
        f"<strong>{len(oai_yes)}</strong> are OpenAI compatible, and "
        f"<strong>{len(with_tpd)}</strong> publish a daily token figure. "
        f"These counts will change the next time the list is updated.</p>"
    )

    return {
        "STATS": stats,
        "TABLE_TPD": table_rows(with_tpd, cols_full) if with_tpd else "<p>No active provider currently publishes a tokens-per-day figure in our list.</p>",
        "TABLE_OFFICIAL": table_rows(sorted(official, key=lambda s: s["name"].lower()), cols_official),
        "TABLE_NO_CARD_OAI": table_rows(sorted(nocard_oai, key=lambda s: s["name"].lower()), cols_full),
        "TABLE_ENDED": table_rows(dropped, cols_full) if dropped else "<p>No ended offers are currently recorded.</p>",
        "list_updated": fmt_utc(data["last_updated"]),
        "site_count": str(len(cat)),
        "active_count": str(len(active)),
        "official_count": str(len(official)),
        "oai_count": str(len(oai_yes)),
    }


# --- HTML shell -----------------------------------------------------------

ANALYTICS_HEAD = f"""<script async src="https://www.googletagmanager.com/gtag/js?id={GA4_ID}"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){{dataLayer.push(arguments);}}
  gtag('js', new Date());
  gtag('config', '{GA4_ID}');
</script>
<!--
  Google AdSense is not active yet. When approved, uncomment the script below
  and replace {ADSENSE_PLACEHOLDER} with the real publisher client id.
  Also edit /ads.txt and uncomment the google.com line with your publisher ID
  ({ADS_TXT_PUB_PLACEHOLDER}).
  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={ADSENSE_PLACEHOLDER}" crossorigin="anonymous"></script>
-->"""


def jsonld_script(objs) -> str:
    if not objs:
        return ""
    if not isinstance(objs, list):
        objs = [objs]
    chunks = []
    for obj in objs:
        chunks.append(
            '<script type="application/ld+json">\n'
            + json.dumps(obj, ensure_ascii=False, indent=2)
            + "\n</script>"
        )
    return "\n".join(chunks)


def crumbs_html(items):
    # items: list of (href, label)
    parts = []
    for i, (href, label) in enumerate(items):
        if i == len(items) - 1:
            parts.append(f"<span>{esc(label)}</span>")
        else:
            parts.append(f'<a href="{attr_esc(href)}">{esc(label)}</a>')
    return '<nav class="crumbs" aria-label="Breadcrumb">' + " / ".join(parts) + "</nav>"


def breadcrumb_ld(items):
    els = []
    for i, (href, label) in enumerate(items, 1):
        els.append({
            "@type": "ListItem",
            "position": i,
            "name": label,
            "item": SITE + href if href.startswith("/") else href,
        })
    # last item should still have item
    if els:
        els[-1]["item"] = SITE + items[-1][0] if items[-1][0].startswith("/") else items[-1][0]
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": els}


def org_entity(*, with_context=False):
    obj = {
        "@type": "Organization",
        "name": SHORT,
        "url": SITE + "/",
        "email": CONTACT_EMAIL,
        "logo": {
            "@type": "ImageObject",
            "url": OG_IMAGE_URL,
            "width": OG_IMAGE_WIDTH,
            "height": OG_IMAGE_HEIGHT,
        },
    }
    if with_context:
        return {"@context": "https://schema.org", **obj}
    return obj


def org_ld():
    return org_entity(with_context=True)


def website_ld(data=None):
    obj = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": NAME,
        "url": SITE + "/",
        "description": "Daily-updated list of sites giving free LLM API tokens, with OpenAI compatibility, base URLs and tokens per day.",
        "publisher": org_entity(),
        "inLanguage": "en",
    }
    if data and data.get("last_updated"):
        obj["dateModified"] = data["last_updated"]
    return obj


def write_bytes(path: Path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_bytes() == data:
        return False
    path.write_bytes(data)
    return True


_FONT_CANDIDATES = [
    Path("/usr/share/fonts/truetype/sand-box/google/Inter/Inter-VariableFont_opsz,wght.ttf"),
    Path("/usr/share/fonts/truetype/sand-box/google/Inter Tight/InterTight-VariableFont_wght.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
]


def _sans_font_path() -> Path:
    for cand in _FONT_CANDIDATES:
        if cand.is_file():
            return cand
    raise SystemExit("No usable sans font found for og.png")


def _font(path: Path, size: int, weight: int = 400):
    font = ImageFont.truetype(str(path), size)
    try:
        axes = font.get_variation_axes()
        values = []
        for axis in axes:
            name = axis["name"]
            if isinstance(name, bytes):
                name = name.decode("utf-8", "ignore")
            lname = name.lower()
            if "weight" in lname or lname == "wght":
                values.append(weight)
            else:
                values.append(axis["default"])
        font.set_variation_by_axes(values)
    except Exception:
        pass
    return font


def _draw_spaced(draw, xy, text, font, fill, spacing=5):
    x, y = xy
    box = draw.textbbox((0, 0), text, font=font)
    y = y - (box[3] - box[1]) / 2 - 2
    for ch in text:
        draw.text((x, y), ch, font=font, fill=fill)
        x += draw.textbbox((0, 0), ch, font=font)[2] + spacing
    return x


def make_og_png() -> bytes:
    """1200x630 Open Graph image in the site's dark theme."""
    w, h = OG_IMAGE_WIDTH, OG_IMAGE_HEIGHT
    bg = (7, 9, 16, 255)
    fg = (238, 242, 255, 255)
    mut = (154, 163, 184, 255)
    acc = (139, 164, 255, 255)
    acc2 = (34, 211, 238, 255)
    font_path = _sans_font_path()

    img = Image.new("RGBA", (w, h), bg)

    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((-280, -260, 620, 420), fill=(99, 102, 241, 70))
    gd.ellipse((620, -200, 1400, 420), fill=(34, 211, 238, 48))
    gd.ellipse((500, 420, 1280, 900), fill=(139, 92, 246, 36))
    img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(90)))

    grid = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grid)
    for x in range(0, w, 52):
        gdraw.line([(x, 0), (x, h)], fill=(255, 255, 255, 255), width=1)
    for y in range(0, h, 52):
        gdraw.line([(0, y), (w, y)], fill=(255, 255, 255, 255), width=1)
    alpha = grid.split()[-1].point(lambda p: int(p * 0.09) if p else 0)
    fade = Image.new("L", (w, h), 0)
    fd = ImageDraw.Draw(fade)
    for y in range(h):
        a = int(255 * max(0, 1 - (y / (h * 0.8)) ** 1.15))
        fd.line([(0, y), (w, y)], fill=a)
    grid.putalpha(Image.composite(alpha, Image.new("L", (w, h), 0), fade))
    img = Image.alpha_composite(img, grid)

    # Logo: rounded tile, gradient ring, cyan centre dot (same motif as the site mark).
    size = 88
    logo = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ld = ImageDraw.Draw(logo)
    ld.rounded_rectangle((0, 0, size - 1, size - 1), radius=int(size * 0.25), fill=(255, 255, 255, 20))
    grad = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gdd = ImageDraw.Draw(grad)
    for y in range(size):
        t = y / max(size - 1, 1)
        colour = (
            int(acc2[0] + (acc[0] - acc2[0]) * t),
            int(acc2[1] + (acc[1] - acc2[1]) * t),
            int(acc2[2] + (acc[2] - acc2[2]) * t),
            255,
        )
        gdd.line([(0, y), (size, y)], fill=colour)
    ring = Image.new("L", (size, size), 0)
    rd = ImageDraw.Draw(ring)
    cx = cy = size / 2
    r_out = size * 0.31
    rd.ellipse((cx - r_out, cy - r_out, cx + r_out, cy + r_out), outline=255, width=int(size * 0.095))
    logo = Image.alpha_composite(logo, Image.composite(grad, Image.new("RGBA", (size, size)), ring))
    ld = ImageDraw.Draw(logo)
    r = size * 0.095
    ld.ellipse((cx - r, cy - r, cx + r, cy + r), fill=acc2)

    pad_x, top = 96, 130
    img.paste(logo, (pad_x, top), logo)

    draw = ImageDraw.Draw(img)
    _draw_spaced(
        draw,
        (pad_x + size + 20, top + size / 2),
        "DAILY-UPDATED",
        _font(font_path, 20, 650),
        acc2,
        spacing=5,
    )
    title_font = _font(font_path, 84, 800)
    title = "Free LLM API Tokens"
    ty = top + size + 40
    draw.text((pad_x, ty), title, font=title_font, fill=fg)
    sub_font = _font(font_path, 32, 500)
    sub = "OpenAI compatibility, published allowances,\nand tokens per day — from official docs only."
    title_h = draw.textbbox((pad_x, ty), title, font=title_font)
    sy = title_h[3] + 28
    draw.multiline_text((pad_x, sy), sub, font=sub_font, fill=mut, spacing=10)
    uy = h - 90
    draw.line([(pad_x, uy - 24), (pad_x + 72, uy - 24)], fill=acc2, width=3)
    draw.text((pad_x, uy), "freellmapi.link", font=_font(font_path, 26, 600), fill=fg)

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def render_page(
    *,
    title: str,
    description: str,
    path: str,
    content: str,
    jsonld=None,
    crumbs=None,
    updated=None,
    extra_head="",
):
    canonical = SITE + (path if path != "/" else "/")
    if path != "/" and canonical.endswith("/"):
        # guides index keeps trailing slash in path "/guides/"
        pass
    og_title = title if title.startswith(SHORT) or title.startswith("Free LLM") else f"{title} — {SHORT}"
    nav = []
    path_n = path.rstrip("/") or "/"
    for href, label in NAV:
        href_n = href.rstrip("/") or "/"
        if href_n == "/":
            current = path_n == "/"
        else:
            current = path_n == href_n or path_n.startswith(href_n + "/")
        cur = ' aria-current="page"' if current else ""
        nav.append(f'<a href="{attr_esc(href)}"{cur}>{esc(label)}</a>')
    footer_links = " ".join(f'<a href="{attr_esc(h)}">{esc(l)}</a>' for h, l in FOOTER)
    ld = jsonld or []
    if crumbs:
        ld = list(ld) + [breadcrumb_ld(crumbs)]
    theme_boot = (
        '(function(){try{var t=localStorage.getItem("theme")||"light";'
        'document.documentElement.setAttribute("data-theme",t);}'
        'catch(e){document.documentElement.setAttribute("data-theme","light");}})();'
    )
    page_title = og_title if "—" in og_title or title.endswith("Tracker") else f"{title} — {SHORT}"
    if path == "/":
        page_title = title
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(page_title)}</title>
<meta name="description" content="{attr_esc(description)}">
<link rel="canonical" href="{attr_esc(canonical)}">
<meta property="og:type" content="{'article' if path.startswith('/guides/') and path != '/guides/' else 'website'}">
<meta property="og:url" content="{attr_esc(canonical)}">
<meta property="og:title" content="{attr_esc(page_title)}">
<meta property="og:description" content="{attr_esc(description)}">
<meta property="og:site_name" content="{attr_esc(NAME)}">
<meta property="og:image" content="{attr_esc(OG_IMAGE_URL)}">
<meta property="og:image:width" content="{OG_IMAGE_WIDTH}">
<meta property="og:image:height" content="{OG_IMAGE_HEIGHT}">
<meta property="og:image:type" content="image/png">
<meta property="og:image:alt" content="{attr_esc(NAME)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{attr_esc(page_title)}">
<meta name="twitter:description" content="{attr_esc(description)}">
<meta name="twitter:image" content="{attr_esc(OG_IMAGE_URL)}">
<meta name="theme-color" content="#f5f9ff">
<meta name="color-scheme" content="light dark">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Cdefs%3E%3ClinearGradient id='g' x1='0' y1='0' x2='1' y2='1'%3E%3Cstop stop-color='%2322d3ee'/%3E%3Cstop offset='1' stop-color='%237c9cff'/%3E%3C/linearGradient%3E%3C/defs%3E%3Crect width='32' height='32' rx='8' fill='%23070910'/%3E%3Ccircle cx='16' cy='16' r='6' fill='none' stroke='url(%23g)' stroke-width='2'/%3E%3Ccircle cx='16' cy='16' r='2' fill='%2322d3ee'/%3E%3C/svg%3E">
<link rel="stylesheet" href="/assets/styles.css?v={esc(asset_version())}">
<link rel="alternate" type="application/rss+xml" title="What&#39;s new — {esc(SHORT)}" href="{attr_esc(SITE + '/feed.xml')}">
<script>{theme_boot}</script>
{ANALYTICS_HEAD}
{jsonld_script(ld)}
{extra_head}
</head>
<body>
<a class="skip" href="#content">Skip to content</a>
<header class="top">
  <div class="wrap top-inner">
    <a class="brand" href="/">
      <svg class="logo" viewBox="0 0 32 32" aria-hidden="true">
        <defs><linearGradient id="lg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#22d3ee"/><stop offset="1" stop-color="#7c9cff"/></linearGradient></defs>
        <rect width="32" height="32" rx="8" fill="currentColor" opacity=".08"/>
        <circle cx="16" cy="16" r="6.5" fill="none" stroke="url(#lg)" stroke-width="2"/>
        <circle cx="16" cy="16" r="2.1" fill="#22d3ee"/>
      </svg>
      Free LLM API Tokens
    </a>
    <details class="nav-menu">
      <summary class="icon-btn nav-toggle" aria-label="Menu">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>
      </summary>
      <nav class="nav" aria-label="Primary">{''.join(nav)}</nav>
    </details>
    <div class="top-actions">
      <button type="button" class="icon-btn" id="themeBtn" aria-label="Toggle light and dark theme" title="Toggle theme">
        <svg class="icon-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M21 14.5A8.5 8.5 0 1 1 9.5 3 7 7 0 0 0 21 14.5z"/></svg>
        <svg class="icon-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6l1.4 1.4M17 17l1.4 1.4M18.4 5.6 17 7M7 17l-1.4 1.4"/></svg>
      </button>
    </div>
  </div>
</header>
{content}
<footer class="site-footer">
  <div class="wrap footer-grid">
    <div class="footer-links">{footer_links}</div>
    <div class="footer-note">
      Not affiliated with any provider. Figures come from each provider’s own pages on the date shown and change often.
      Never share your API keys.
      Contact: <a href="mailto:{esc(CONTACT_EMAIL)}">{esc(CONTACT_EMAIL)}</a>.
    </div>
  </div>
</footer>
<script src="/assets/site.js?v={esc(asset_version())}" defer></script>
</body>
</html>
"""


def article_page(meta, body_html, data, crumbs, path, extra_ld=None):
    updated = meta.get("date_modified") or meta.get("date_published") or data["last_updated"][:10]
    header = crumbs_html(crumbs) + f"<h1 class=\"page-title\">{esc(meta['title'])}</h1>"
    if meta.get("lede"):
        header += f"<p class=\"page-lede\">{esc(meta['lede'])}</p>"
    header += f'<p class="page-updated">Last updated {esc(fmt_date(updated[:10]) if len(updated)>=10 else updated)}. The provider figures on this page follow the tracker snapshot of {esc(fmt_utc(data["last_updated"]))}.</p>'
    related = meta.get("related") or ""
    related_html = ""
    if related:
        # filled later if needed
        related_html = related
    content = f'<main id="content" class="wrap page"><article class="prose">{header}{body_html}{related_html}</article></main>'
    desc = meta["description"]
    schema_type = meta.get("schema") or "TechArticle"
    if schema_type == "Article":
        schema_type = "TechArticle"
    page_url = SITE + path
    ld = [
        {
            "@context": "https://schema.org",
            "@type": schema_type,
            "headline": meta["title"],
            "description": desc,
            "datePublished": meta.get("date_published", "2026-11-12"),
            "dateModified": updated[:10] if isinstance(updated, str) else "2026-11-12",
            "author": org_entity(),
            "publisher": org_entity(),
            "image": OG_IMAGE_URL,
            "url": page_url,
            "mainEntityOfPage": {"@type": "WebPage", "@id": page_url},
            "inLanguage": "en",
        }
    ]
    if extra_ld:
        ld.extend(extra_ld if isinstance(extra_ld, list) else [extra_ld])
    return render_page(
        title=meta["title"],
        description=desc,
        path=path,
        content=content,
        jsonld=ld,
        crumbs=crumbs,
    )


def write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.write_text(text, encoding="utf-8")
    return True


def guide_index_cards(guides, limit=None):
    items = guides if limit is None else guides[:limit]
    cards = []
    for g in items:
        href = f"/guides/{g['slug']}"
        cards.append(
            f'<a class="guide-card" href="{attr_esc(href)}"><h2>{esc(g["title"])}</h2>'
            f'<p>{esc(g["description"])}</p></a>'
        )
    return '<div class="guide-grid">' + "".join(cards) + "</div>"


def related_block(slugs, by_slug):
    items = []
    for sl in slugs:
        g = by_slug.get(sl)
        if not g:
            raise SystemExit(f"related slug not found: {sl}")
        items.append(f'<li><a href="/guides/{esc(g["slug"])}">{esc(g["title"])}</a></li>')
    if not items:
        return ""
    return '<aside class="related"><h2>Related guides</h2><ul>' + "".join(items) + "</ul></aside>"


def howto_ld(name, description, url, steps):
    return {
        "@context": "https://schema.org",
        "@type": "HowTo",
        "name": name,
        "description": description,
        "url": url,
        "step": [
            {"@type": "HowToStep", "position": i, "name": s[0], "text": s[1]}
            for i, s in enumerate(steps, 1)
        ],
    }


def faq_ld(pairs, url=None):
    obj = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": q,
                "acceptedAnswer": {"@type": "Answer", "text": a},
            }
            for q, a in pairs
        ],
    }
    if url:
        obj["url"] = url
    return obj


HOME_FAQS = [
    (
        "What does OpenAI compatible mean?",
        "You can use the official OpenAI SDK or any client that talks to OpenAI’s API. Just change the base URL and use the provider’s API key. “Partial” means only some features or models work that way.",
    ),
    (
        "What are tokens per day?",
        "A token is a small chunk of text the model reads or writes — a few characters or a short word. The daily figure is the provider’s published free limit, when they publish one. If they do not, we show “Not published” rather than guessing.",
    ),
    (
        "What does the relay warning mean?",
        "Those sites are unofficial gateways or resellers. They forward your prompts to other providers. Do not send private or sensitive data through them.",
    ),
    (
        "Do I need a credit card?",
        "It depends on the provider. Use the “No card needed” filter to narrow the list, then confirm on their site — some ask for a card later, or after a trial credit runs out.",
    ),
    (
        "Do I need a phone number?",
        "Only some providers say so on their official pages. Use the “No phone needed” filter to see entries we could confirm do not require a phone. If the field says “Not published”, check their sign-up page — we do not guess.",
    ),
    (
        "What do the offer type badges mean?",
        "“Free forever” is a renewing free tier. “Free credit” is a signup credit or a time-limited allowance. “Free with paid plan” is a free API that is only included with a paid product. We only set this when official pages make the type clear; otherwise it stays “Not published”.",
    ),
    (
        "Why does it say “Not published”?",
        "The provider has not published that figure on their public pages. We never invent quotas, prices or endpoints.",
    ),
    (
        "How often is this list updated?",
        "Every day. The “last checked” time at the top is when the list was last reviewed, shown in UTC.",
    ),
]


def provider_anchor(s: dict) -> str:
    slug = re.sub(r"[^a-z0-9-]+", "-", str(s.get("id") or "").lower()).strip("-")
    return f"provider-{slug or 'unknown'}"


def provider_page_url(s: dict) -> str:
    return f"{SITE}/#{provider_anchor(s)}"


def fmt_compact(n) -> str:
    if n is None:
        return "Not published"
    n = int(n)
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M" if n % 1_000_000 else f"{n // 1_000_000}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K" if n % 1_000 else f"{n // 1_000}K"
    return str(n)


def allowance_text(s: dict) -> str:
    return published(re.sub(r"^DROPPED:\s*", "", s.get("free_allowance") or "", flags=re.I))


def itemlist_ld(data):
    elements = []
    for i, s in enumerate(sorted(data["sites"], key=lambda x: x["name"].lower()), 1):
        elements.append({
            "@type": "ListItem",
            "position": i,
            "name": s["name"],
            "url": provider_page_url(s),
        })
    return {
        "@context": "https://schema.org",
        "@type": "ItemList",
        "name": "Free LLM API token providers",
        "description": "Catalogue of free and free-tier LLM API providers, with published allowances and OpenAI compatibility.",
        "url": SITE + "/",
        "dateModified": data["last_updated"],
        "itemListOrder": "https://schema.org/ItemListUnordered",
        "numberOfItems": len(elements),
        "itemListElement": elements,
    }


def dataset_ld(data):
    active = sum(1 for s in catalogue_sites(data) if not is_dropped(s))
    return {
        "@context": "https://schema.org",
        "@type": "Dataset",
        "name": NAME,
        "description": (
            "A daily-updated catalogue of free and free-tier LLM API providers, recording published "
            "allowances, OpenAI compatibility, base URLs, tokens per day, rate limits, card requirements "
            "and relay-risk flags. Missing official figures are recorded as Not published. "
            f"This snapshot lists {len(catalogue_sites(data))} providers, of which {active} are active offers."
        ),
        "url": SITE + "/",
        "identifier": SITE + "/data.json",
        "dateModified": data["last_updated"],
        "isAccessibleForFree": True,
        "license": SITE + "/terms",
        "creator": org_entity(),
        "publisher": org_entity(),
        "keywords": [
            "free LLM API",
            "OpenAI compatible API",
            "API tokens",
            "free-tier language models",
        ],
        "variableMeasured": [
            "openai_compatible",
            "free_allowance",
            "tokens_per_day",
            "base_url",
            "card_required",
            "free_type",
            "phone_required",
            "data_training",
            "limits",
            "relay_risk",
        ],
        "distribution": [
            {
                "@type": "DataDownload",
                "encodingFormat": "application/json",
                "contentUrl": SITE + "/data.json",
                "name": "data.json",
            },
            {
                "@type": "DataDownload",
                "encodingFormat": "application/schema+json",
                "contentUrl": SITE + "/schema.json",
                "name": "schema.json",
            },
            {
                "@type": "DataDownload",
                "encodingFormat": "text/plain",
                "contentUrl": SITE + "/llms-full.txt",
                "name": "llms-full.txt",
            },
        ],
    }


def is_complete_row(s: dict) -> bool:
    allow = allowance_text(s)
    has_allow = bool(allow) and allow != "Not published"
    limits = published(s.get("limits"))
    has_detail = bool(s.get("tokens_per_day")) or has_base(s) or limits != "Not published"
    return has_allow and has_detail


def key_limit_text(s: dict) -> str:
    limits = published(s.get("limits"))
    if limits != "Not published":
        return limits
    if s.get("tokens_per_day"):
        return f"{fmt_compact(s['tokens_per_day'])} tokens / day"
    return ""


def provider_card_html(s: dict) -> str:
    dropped = is_dropped(s)
    ft = free_type_of(s)
    type_b = free_type_badge(ft)
    key_limit = key_limit_text(s)
    if has_base(s):
        base = (
            f'<div class="base-row"><code title="{attr_esc(s["base_url"])}">{esc(s["base_url"])}</code>'
            f'<button type="button" class="copy" title="Copy base URL" aria-label="Copy base URL" data-c="{attr_esc(s["base_url"])}">Copy</button></div>'
        )
    else:
        base = '<span class="mut">Base URL not published</span>'
    notes = (
        f'<div class="extra"><dt>Notes</dt><dd>{esc(s["notes"])}</dd></div>'
        if s.get("notes")
        else ""
    )
    model_links = provider_model_links_html(s)
    media_models = media_models_html(s)
    tpd = f'{s["tokens_per_day"]:,}' if s.get("tokens_per_day") else "Not published"
    phone = published(phone_of(s))
    code = starter_code(s)
    curl = curl_code(s)
    starter = ""
    if code or curl:
        bits = ['<div class="starter">']
        if curl:
            bits.append(
                f'<div class="snippet"><button type="button" class="copy copy-snip" data-c="{attr_esc(curl)}">Copy curl</button>'
                f"<pre>{esc(curl)}</pre></div>"
            )
        if code:
            bits.append(
                f'<div class="snippet"><button type="button" class="copy copy-snip" data-c="{attr_esc(code)}">Copy Python</button>'
                f"<pre>{esc(code)}</pre></div>"
            )
        bits.append(
            "<p class=\"extra\">Copy the model id from the provider’s official docs. Do not guess it.</p></div>"
        )
        starter = "".join(bits)
    limits = published(s.get("limits"))
    oai = s.get("openai_compatible")
    extra_badges = ""
    if oai == "yes":
        extra_badges += '<span class="b ok">OpenAI compatible</span>'
    elif oai == "partial":
        extra_badges += '<span class="b part">OpenAI: partial</span>'
    elif oai == "no":
        extra_badges += '<span class="b no">Not OpenAI compatible</span>'
    if s.get("tokens_per_day"):
        extra_badges += f'<span class="b tpd">{esc(fmt_compact(s["tokens_per_day"]))} / day</span>'
    if s.get("category") == "official":
        extra_badges += '<span class="b off">Official provider</span>'
    if s.get("relay_risk"):
        extra_badges += '<span class="b risk">Relay warning</span>'
    if dropped:
        extra_badges += '<span class="b end">Ended</span>'
    anchor = provider_anchor(s)
    share_url = f"{SITE}/#{anchor}"
    tint = tint_class(ft)
    cls = "card dropped reveal" if dropped else "card reveal"
    if tint:
        cls += " " + tint
    more_badges = f'<div class="badges">{extra_badges}</div>' if extra_badges else ""
    limits_row = (
        f'<div class="extra"><dt>Limits</dt><dd>{esc(limits)}</dd></div>'
        if limits != "Not published"
        else ""
    )
    key_html = f'<p class="key-limit">{esc(key_limit)}</p>' if key_limit else ""
    return (
        f'<article class="{cls}" id="{attr_esc(anchor)}" data-provider="{attr_esc(s.get("id") or "")}">'
        f'<div class="card-top"><h2><a href="{attr_esc(s["url"])}" target="_blank" rel="noopener nofollow">{esc(s["name"])}</a></h2>'
        f"{type_b}"
        f'<a class="visit" href="{attr_esc(s["url"])}" target="_blank" rel="noopener nofollow">Visit ↗</a></div>'
        f"{media_icons_html(s)}"
        f'<p class="offer">{esc(allowance_text(s))}</p>'
        f"{key_html}"
        f'<div class="card-foot">{base}'
        f'<button type="button" class="card-share copy" data-c="{attr_esc(share_url)}" aria-label="Copy share link for {attr_esc(s["name"])}">Share</button>'
        f"</div>"
        f'<details class="more"><summary>More</summary><div class="more-body"><button type="button" class="more-close" aria-label="Close details">Close</button>'
        f"{more_badges}"
        f'<div class="meta">'
        f"<div><dt>Tokens per day</dt><dd>{esc(tpd)}</dd></div>"
        f'<div><dt>Card needed</dt><dd>{esc(published(s.get("card_required")))}</dd></div>'
        f"<div><dt>Phone needed</dt><dd>{esc(phone)}</dd></div>"
        f'<div><dt>Offer type</dt><dd>{esc(free_type_label(s.get("free_type")))}</dd></div>'
        f"</div>"
        f"{limits_row}{notes}{media_models}{model_links}{starter}"
        f'<div class="extra"><dt>Source</dt><dd><a href="{attr_esc(s["url"])}" target="_blank" rel="noopener nofollow">Official page</a></dd>'
        f' · <dt>Last verified</dt><dd>{esc(fmt_date(s.get("last_updated")))}</dd></div>'
        f"</div></details>"
        f"</article>"
    )


def provider_cards_html(sites) -> str:
    # Default homepage view is LLM rows. Newest first, complete rows before sparse.
    llm = [s for s in sites if is_llm_row(s)]
    ordered = sorted(llm, key=lambda s: s["name"].lower())
    ordered = sorted(ordered, key=lambda s: s.get("first_reported") or "", reverse=True)
    ordered = sorted(ordered, key=lambda s: not is_complete_row(s))
    return "".join(provider_card_html(s) for s in ordered) + sponsor_slot_html()


def provider_table_html(data) -> str:
    rows = []
    for s in sorted(data["sites"], key=lambda x: (is_dropped(x), x["name"].lower())):
        status = "Ended" if is_dropped(s) else "Active"
        tr_cls = ' class="ended"' if is_dropped(s) else ""
        name = (
            f'<a href="{attr_esc(s["url"])}" rel="noopener nofollow">{esc(s["name"])}</a>'
        )
        base = f'<code>{esc(s["base_url"])}</code>' if has_base(s) else "Not published"
        rows.append(
            f'<tr{tr_cls}>'
            f'<th scope="row">{name}</th>'
            f"<td>{esc(status)}</td>"
            f"<td>{esc(oai_label(s))}</td>"
            f"<td>{esc(allowance_text(s))}</td>"
            f"<td>{esc(fmt_num(s.get('tokens_per_day')))}</td>"
            f"<td>{esc(published(s.get('card_required')))}</td>"
            f"<td>{esc(published(phone_of(s)))}</td>"
            f"<td>{esc(free_type_label(s.get('free_type')))}</td>"
            f"<td>{base}</td>"
            f"<td>{'Yes' if s.get('relay_risk') else 'No'}</td>"
            f"<td>{esc(fmt_date(s.get('last_updated')))}</td>"
            f"</tr>"
        )
    cap = (
        f"Free and free-tier LLM API providers, snapshot "
        f"{esc(fmt_utc(data['last_updated']))}."
    )
    return (
        '<div class="catalog-wrap"><table class="catalog">'
        f"<caption>{cap}</caption>"
        "<thead><tr>"
        '<th scope="col">Provider</th><th scope="col">Status</th>'
        '<th scope="col">OpenAI compatible</th><th scope="col">Free allowance</th>'
        '<th scope="col">Tokens/day</th><th scope="col">Card</th>'
        '<th scope="col">Phone</th><th scope="col">Offer type</th>'
        '<th scope="col">Base URL</th><th scope="col">Relay warning</th>'
        '<th scope="col">Last verified</th>'
        "</tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></div>"
    )


def provider_model_links_html(s: dict) -> str:
    links = MODELS_BY_PROVIDER.get(s.get("id") or "") or []
    if not links:
        return ""
    parts = ", ".join(
        f'<a href="/models/{attr_esc(item["slug"])}">{esc(item["name"])}</a>'
        for item in links
    )
    return (
        '<div class="extra model-links"><dt>Named in our model pages</dt>'
        f"<dd>{parts}</dd></div>"
    )


def prepare_features(data: dict) -> None:
    """Compute changelog and model pages once per build, from data.json + git."""
    global CHANGES, MODEL_PAGES, MODEL_SKIPPED, MODELS_BY_PROVIDER
    CHANGES = site_features.collect_changes(HERE, data)
    pages, skipped, by_provider = site_features.collect_model_families(data, is_dropped)
    MODEL_PAGES = pages
    MODEL_SKIPPED = skipped
    MODELS_BY_PROVIDER = by_provider


def _provider_href(pid: str, name: str) -> str:
    return f'<a href="/#{attr_esc(provider_anchor({"id": pid}))}">{esc(name)}</a>'


def changelog_day_items(day: dict, *, link_providers: bool = True) -> list[str]:
    items = []
    if day.get("initial"):
        items.append(esc(day["initial"]["text"]))
    for row in day.get("added") or []:
        name = _provider_href(row["id"], row["name"]) if link_providers else esc(row["name"])
        items.append(f"Added {name}.")
    for row in day.get("removed") or []:
        items.append(f"Removed {esc(row['name'])} from the list.")
    for row in day.get("changed") or []:
        name = _provider_href(row["id"], row["name"]) if link_providers else esc(row["name"])
        items.append(f"Updated {name}: {esc(site_features._human_fields(row['fields']))}.")
    for note in day.get("catalogue_notes") or []:
        items.append(esc(note))
    for note in day.get("notes") or []:
        items.append(esc(note))
    return items


def changelog_html(data) -> str:
    """Homepage teaser: the most recent days from the git-derived changelog."""
    days = (CHANGES.get("days") or [])[:5]
    parts = []
    for day in days:
        items = "".join(f"<li>{item}</li>" for item in changelog_day_items(day))
        parts.append(f"<h3>{esc(fmt_date(day['date']))}</h3><ul>{items}</ul>")
    if not parts:
        # Fall back to the recorded data.json changelog if git produced nothing.
        for c in sorted(data.get("changelog") or [], key=lambda x: x["date"], reverse=True)[:5]:
            items = "".join(f"<li>{esc(i)}</li>" for i in c.get("items") or [])
            parts.append(f"<h3>{esc(fmt_date(c['date']))}</h3><ul>{items}</ul>")
    more = (
        '<p class="news-more">See the full <a href="/new">What’s new</a> page '
        'or subscribe to the <a href="/feed.xml">RSS feed</a>.</p>'
    )
    return "".join(parts) + more


def models_teaser_html() -> str:
    if not MODEL_PAGES:
        return ""
    pills = "".join(
        f'<a class="model-pill" href="/models/{attr_esc(f["slug"])}">'
        f'{esc(f["name"])} <span>{f["total_count"]}</span></a>'
        for f in MODEL_PAGES
    )
    return (
        '<section class="wrap home-models" aria-labelledby="models-teaser-title">'
        '<h2 id="models-teaser-title">Where can I use these models for free?</h2>'
        '<p class="models-lede">A page for each model family that at least two providers in our data name. '
        "We only list a provider when that family already appears in its entry — we do not guess the rest of a catalogue.</p>"
        f'<div class="model-pills">{pills}</div>'
        '<p><a href="/models/">All model pages →</a></p>'
        "</section>"
    )


def models_by_provider_json() -> str:
    return json.dumps(MODELS_BY_PROVIDER, ensure_ascii=False)


def apply_home_placeholders(home: str, data: dict) -> str:
    active = [s for s in data["sites"] if not is_dropped(s)]
    def _media_count(field: str) -> int:
        return sum(1 for s in data.get("sites") or [] if (s.get(field) or "").strip())

    replacements = {
        "<!-- HOME_COUNT -->": str(len(catalogue_sites(data))),
        "<!-- HOME_TOTAL_COUNT -->": str(len(data.get("sites") or [])),
        "<!-- IMAGE_COUNT -->": str(_media_count("image_models")),
        "<!-- VIDEO_COUNT -->": str(_media_count("video_models")),
        "<!-- VOICE_COUNT -->": str(_media_count("voice_models")),
        "<!-- UNCENSORED_COUNT -->": str(sum(1 for s in data["sites"] if s.get("uncensored") is True and not str(s.get("free_allowance") or "").startswith("DROPPED"))),
        "<!-- HOME_LAST_UPDATED -->": fmt_date(data["last_updated"][:10]),
        "<!-- HOME_LAST_UPDATED_ISO -->": data["last_updated"],
        "<!-- HOME_LAST_CHECKED -->": fmt_utc(data["last_updated"]),
        "<!-- NEW_THIS_WEEK -->": new_this_week_html(data),
        "<!-- PROVIDER_CARDS -->": provider_cards_html(active),
        "<!-- PROVIDER_TABLE -->": provider_table_html(data),
        "<!-- CHANGELOG -->": changelog_html(data),
        "<!-- MODELS_TEASER -->": models_teaser_html(),
        "<!-- MODELS_BY_PROVIDER -->": models_by_provider_json(),
    }
    for token, value in replacements.items():
        home = home.replace(token, value)
    return home


def whats_new_content(data: dict) -> str:
    days = CHANGES.get("days") or []
    earlier = CHANGES.get("earlier_notes") or []
    source = CHANGES.get("source")
    lede = (
        "<p class=\"page-lede\">This page lists providers added, changed or removed on the tracker, "
        "grouped by date. Later entries are computed from the git history of <code>data.json</code>. "
        "We never invent a date or an entry.</p>"
    )
    if source == "git" and days:
        lede += (
            f'<p class="page-updated">Last updated {esc(fmt_date(days[0]["date"]))}. '
            f'The tracker snapshot on this page is {esc(fmt_utc(data["last_updated"]))}.</p>'
        )
    else:
        lede += (
            f'<p class="page-updated">The tracker snapshot on this page is {esc(fmt_utc(data["last_updated"]))}.</p>'
        )
    blocks = [
        crumbs_html([("/", "Home"), ("/new", "What’s new")]),
        '<h1 class="page-title">What’s new</h1>',
        lede,
        '<p class="feed-line">Subscribe: <a href="/feed.xml">RSS feed</a>. Machine-readable copy: <a href="/changes.json">changes.json</a>.</p>',
    ]

    def day_section(day: dict) -> str:
        items = changelog_day_items(day)
        return (
            f'<section class="change-day" id="{attr_esc(day["date"])}">'
            f'<h2>{esc(fmt_date(day["date"]))}</h2>'
            f'<ul>{"".join(f"<li>{item}</li>" for item in items)}</ul>'
            "</section>"
        )

    recent, older = days[:7], days[7:]
    blocks.extend(day_section(day) for day in recent)
    if older:
        n = len(older)
        blocks.append(
            f'<details class="older-changes"><summary>Earlier updates ({n} day{"s" if n != 1 else ""})</summary>'
            + "".join(day_section(day) for day in older)
            + "</details>"
        )
    if earlier:
        earlier_html = [
            "<h2 id=\"earlier-notes\">Earlier notes recorded in the first published data file</h2>"
            "<p>These lines were already in <code>data.json</code> when the repository was first published "
            f"on {esc(fmt_date('2026-10-26'))}. The dates below are the dates stored in that file, not later git commits.</p>"
        ]
        for entry in earlier:
            items = "".join(f"<li>{esc(i)}</li>" for i in entry["items"])
            earlier_html.append(
                f'<section class="change-day" id="note-{attr_esc(entry["date"])}">'
                f'<h3>{esc(fmt_date(entry["date"]))}</h3><ul>{items}</ul></section>'
            )
        blocks.append(
            '<details class="older-changes"><summary>Earlier notes recorded in the first published data file</summary>'
            + "".join(earlier_html)
            + "</details>"
        )
    if len(blocks) <= 4 and not days and not earlier:
        blocks.append("<p>No changelog entries are available yet.</p>")
    return '<main id="content" class="wrap page"><article class="prose">' + "".join(blocks) + "</article></main>"


def feed_xml(data: dict) -> str:
    days = CHANGES.get("days") or []
    if days:
        latest = _parse_iso(days[0]["latest_iso"])
    else:
        latest = dt.datetime.fromisoformat(data["last_updated"])
        if latest.tzinfo is None:
            latest = latest.replace(tzinfo=UTC)
    items = []
    for day in days:
        title_bits = []
        if day.get("added"):
            n = len(day["added"])
            title_bits.append(f"{n} provider{'s' if n != 1 else ''} added")
        if day.get("changed"):
            n = len(day["changed"])
            title_bits.append(f"{n} updated")
        if day.get("removed"):
            n = len(day["removed"])
            title_bits.append(f"{n} removed")
        if not title_bits and day.get("initial"):
            title_bits.append(day["initial"]["text"])
        if not title_bits:
            title_bits.append("Tracker updates")
        title = f"{fmt_date(day['date'])}: " + ", ".join(title_bits)
        lis = "".join(f"<li>{item}</li>" for item in changelog_day_items(day, link_providers=False))
        desc = f"<p>Changes recorded on {esc(fmt_date(day['date']))}.</p><ul>{lis}</ul>"
        link = f"{SITE}/new#{day['date']}"
        pub = _parse_iso(day["latest_iso"])
        items.append(
            "    <item>\n"
            f"      <title>{esc(title)}</title>\n"
            f"      <link>{esc(link)}</link>\n"
            f"      <guid isPermaLink=\"true\">{esc(link)}</guid>\n"
            f"      <pubDate>{esc(format_datetime(pub))}</pubDate>\n"
            f"      <description>{esc(desc)}</description>\n"
            "    </item>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "  <channel>\n"
        f"    <title>{esc(SHORT)} — What’s new</title>\n"
        f"    <link>{esc(SITE + '/new')}</link>\n"
        f"    <atom:link href=\"{esc(SITE + '/feed.xml')}\" rel=\"self\" type=\"application/rss+xml\"/>\n"
        "    <description>Providers added, changed or removed on the Free LLM API Tokens tracker, grouped by date.</description>\n"
        "    <language>en</language>\n"
        f"    <lastBuildDate>{esc(format_datetime(latest))}</lastBuildDate>\n"
        + "\n".join(items)
        + "\n  </channel>\n</rss>\n"
    )


def _parse_iso(iso: str) -> dt.datetime:
    d = dt.datetime.fromisoformat(iso)
    if d.tzinfo is None:
        d = d.replace(tzinfo=UTC)
    return d.astimezone(UTC)


def model_family_faqs(fam: dict, data: dict) -> list[tuple[str, str]]:
    name = fam["name"]
    providers = fam["providers"]
    active = [p for p in providers if not p["dropped"]]
    ended = [p for p in providers if p["dropped"]]
    names = ", ".join(p["site"]["name"] for p in providers)
    oai_yes = [p for p in active if p["site"].get("openai_compatible") == "yes"]
    no_card = [
        p for p in active
        if (p["site"].get("card_required") or "").strip().lower().startswith("no")
        and (p["site"].get("card_required") or "").strip().lower() != "none"
    ]
    labeled = "video generation" if fam.get("slug") == "video" else name
    a1 = (
        f"{len(providers)} provider{'s' if len(providers) != 1 else ''} in our "
        f"{fmt_utc(data['last_updated'])} snapshot name {a_or_an(labeled)} {labeled} model: {names}. "
        "We only list a provider here when that name already appears in our data. "
        "Catalogues change, so confirm on the official page before you rely on an entry."
    )
    if ended:
        a1 += f" {len(ended)} of these {'is' if len(ended) == 1 else 'are'} marked as an ended offer in our list."
    if oai_yes:
        a2 = (
            f"{len(oai_yes)} of the {len(active) or len(providers)} active entries "
            f"{'is' if len(oai_yes) == 1 else 'are'} marked OpenAI compatible in our data: "
            + ", ".join(p["site"]["name"] for p in oai_yes)
            + ". The others are marked no, partial, or Not published — see the table on this page."
        )
    else:
        a2 = (
            f"None of the active {name} entries in this snapshot are marked “yes” for OpenAI compatibility. "
            "Check the table for Partial or Not published, and confirm on the official docs."
        )
    if no_card:
        a3 = (
            f"{len(no_card)} active entr{'y' if len(no_card) == 1 else 'ies'} in this list "
            f"{'says' if len(no_card) == 1 else 'say'} no card is required: "
            + ", ".join(p["site"]["name"] for p in no_card)
            + ". Others may ask for a card, a top-up, or do not publish this. Confirm on the sign-up page."
        )
    else:
        a3 = (
            "None of the active entries on this page are recorded as “No” for a card. "
            "Some may say Yes, Top-up, or Not published. Confirm on the provider’s sign-up page."
        )
    a4 = (
        "The provider has not published that figure on their public pages, or we could not find it. "
        "We never invent quotas, prices or endpoints."
    )
    a5 = (
        f"No. This page only includes providers that already name {name} in our data file. "
        "A gateway may offer the model without that name appearing in our notes, allowance or limits, "
        "and we do not guess those catalogues."
    )
    return [
        (f"Where can I use {name} for free via API?", a1),
        (f"Which of these {name} providers are OpenAI compatible?", a2),
        ("Do I need a credit card?", a3),
        ("Why do some fields say Not published?", a4),
        (f"Is this every site that hosts {name}?", a5),
    ]


def model_snippet(fam: dict) -> str:
    """Python starter from the first OpenAI-compatible provider with a published base URL."""
    official = []
    other = []
    for item in fam["providers"]:
        s = item["site"]
        if item["dropped"]:
            continue
        if s.get("openai_compatible") == "yes" and has_base(s) and str(s["base_url"]).startswith("http") and "{" not in str(s["base_url"]):
            (official if s.get("category") == "official" else other).append(s)
    s = (official or other or [None])[0]
    if not s:
        return (
            "<p>None of the providers on this page currently have both OpenAI compatibility "
            "and a published base URL in our data, so we do not invent a snippet. "
            "Copy the endpoint and model id from the provider’s official docs.</p>"
        )
    code = starter_code(s)
    if not code:
        return (
            "<p>We do not have a complete OpenAI-compatible starter for a provider on this page, "
            "so we do not invent one. Copy the endpoint and model id from the official docs.</p>"
        )
    block = (
        '<div class="snippet"><button type="button" class="copy copy-snip" data-c="'
        + attr_esc(code)
        + '">Copy</button><pre>'
        + esc(code)
        + "</pre></div>"
    )
    return (
        f"<p>This example uses the published base URL for <a href=\"/#{attr_esc(provider_anchor(s))}\">{esc(s['name'])}</a>. "
        "Replace <code>MODEL_ID</code> with the model id from that provider’s official docs. "
        "We do not guess the id.</p>"
        + block
    )


def model_table(fam: dict) -> str:
    spec = site_features.family_spec(fam["slug"])
    rows = []
    for item in fam["providers"]:
        s = item["site"]
        status = "Ended" if item["dropped"] else "Active"
        tr_cls = ' class="ended"' if item["dropped"] else ""
        status_badge = (
            ' <span class="b end">Ended</span>' if item["dropped"] else ""
        )
        name = (
            f'<a href="/#{attr_esc(provider_anchor(s))}">{esc(s["name"])}</a>'
            f"{status_badge}"
            f' · <a href="{attr_esc(s["url"])}" rel="noopener nofollow">Official page</a>'
        )
        base = f'<code>{esc(s["base_url"])}</code>' if has_base(s) else "Not published"
        excerpt = site_features.excerpt_for(item, spec["pattern"])
        named = esc(excerpt) if excerpt else "—"
        extra = (
            '<details class="more-meta">'
            "<summary>Base URL and extra details</summary>"
            "<dl>"
            f"<div><dt>Base URL</dt> <dd>{base}</dd></div>"
            f"<div><dt>Named in our data as</dt> <dd>{named}</dd></div>"
            f"<div><dt>Tokens/day</dt> <dd>{esc(fmt_num(s.get('tokens_per_day')))}</dd></div>"
            f"<div><dt>Limits</dt> <dd>{esc(published(s.get('limits')))}</dd></div>"
            f"<div><dt>Card needed</dt> <dd>{esc(published(s.get('card_required')))}</dd></div>"
            f"<div><dt>Status</dt> <dd>{esc(status)}</dd></div>"
            f"<div><dt>Last verified</dt> <dd>{esc(fmt_date(s.get('last_updated')))}</dd></div>"
            "</dl>"
            "</details>"
        )
        rows.append(
            f"<tr{tr_cls}>"
            f"<th scope=\"row\">{name}{extra}</th>"
            f'<td data-label="Free limit">{esc(allowance_text(s))}</td>'
            f'<td data-label="OpenAI compatible">{esc(oai_label(s))}</td>'
            "</tr>"
        )
    cap = (
        f'Providers in our list that name {esc(fam["name"])}. '
        "Figures are copied from each provider’s own pages. “Not published” means no official number was found."
    )
    return (
        '<div class="catalog-wrap"><table class="catalog model-catalog">'
        f"<caption>{cap}</caption>"
        "<thead><tr>"
        '<th scope="col">Provider</th>'
        '<th scope="col">Free limit</th>'
        '<th scope="col">OpenAI compatible</th>'
        "</tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></div>"
    )


def model_page_content(fam: dict, data: dict) -> str:
    name = fam["name"]
    n = fam["total_count"]
    header = (
        crumbs_html([("/", "Home"), ("/models", "Models"), (f"/models/{fam['slug']}", name)])
        + f'<h1 class="page-title">Where can I use {esc(name)} for free via API?</h1>'
        + (
            f'<p class="page-lede">{n} provider{"s" if n != 1 else ""} in our tracker name {a_or_an(name)} {esc(name)} model. '
            "A provider appears here only when that name is already in our data — we do not guess the rest of a catalogue. "
            "Figures change often; confirm on the official page before you rely on them.</p>"
        )
        + (
            f'<p class="page-updated">Last updated {esc(fmt_date(data["last_updated"][:10]))}. '
            f'Tracker snapshot: {esc(fmt_utc(data["last_updated"]))}.</p>'
        )
    )
    faqs = model_family_faqs(fam, data)
    faq_html = '<section class="faq" aria-labelledby="model-faq"><h2 id="model-faq">Common questions</h2>' + "".join(
        f"<details{' open' if i == 0 else ''}><summary>{esc(q)}</summary><p>{esc(a)}</p></details>"
        for i, (q, a) in enumerate(faqs)
    ) + "</section>"
    others = "".join(
        f'<li><a href="/models/{attr_esc(f["slug"])}">{esc(f["name"])}</a> ({f["total_count"]})</li>'
        for f in MODEL_PAGES
        if f["slug"] != fam["slug"]
    )
    related = (
        '<aside class="related"><h2>Other model pages</h2><ul>'
        + others
        + '<li><a href="/models/">All model pages</a></li></ul></aside>'
        if others
        else ""
    )
    return (
        f'<main id="content" class="wrap page">'
        f'<article class="prose">{header}'
        f"<h2>Providers that name {esc(name)}</h2>"
        f"<p>The table lists the published free limit and OpenAI compatibility from our data. "
        "The base URL, rate limits and the clause that names this family are under each provider.</p></article>"
        f"{model_table(fam)}"
        f'<article class="prose"><h2>Example request</h2>{model_snippet(fam)}{faq_html}{related}</article>'
        "</main>"
    )


def models_index_content(data: dict) -> str:
    cards = []
    for fam in MODEL_PAGES:
        cards.append(
            f'<a class="guide-card" href="/models/{attr_esc(fam["slug"])}">'
            f'<h2>{esc(fam["name"])}</h2>'
            f'<p>{fam["total_count"]} providers in our data name {a_or_an(fam['name'])} {esc(fam['name'])} model. '
            f'Where can I use {esc(fam["name"])} for free via API?</p></a>'
        )
    grid = '<div class="guide-grid">' + "".join(cards) + "</div>" if cards else "<p>No model family currently has two or more providers in our data.</p>"
    skipped = ""
    if MODEL_SKIPPED:
        bits = ", ".join(
            f'{esc(f["name"])} ({f["total_count"]} provider{"s" if f["total_count"] != 1 else ""}: '
            + ", ".join(esc(p["site"]["name"]) for p in f["providers"])
            + ")"
            for f in MODEL_SKIPPED
        )
        skipped = (
            "<h2>Families named by fewer than two providers</h2>"
            "<p>We only publish a model page when at least two providers in our data name that family. "
            f"Currently that excludes {bits}. A page will appear when a second provider in our data names the family.</p>"
        )
    header = (
        crumbs_html([("/", "Home"), ("/models", "Models")])
        + '<h1 class="page-title">Free LLM APIs by model family</h1>'
        + (
            '<p class="page-lede">These pages answer “Where can I use this model for free via API?” '
            "for families that at least two providers in our tracker already name. "
            "We do not invent availability from a gateway’s full catalogue.</p>"
        )
        + (
            f'<p class="page-updated">Last updated {esc(fmt_date(data["last_updated"][:10]))}. '
            f'Tracker snapshot: {esc(fmt_utc(data["last_updated"]))}.</p>'
        )
    )
    return (
        f'<main id="content" class="wrap page"><article class="prose">{header}</article>'
        f"{grid}"
        f'<article class="prose">{skipped}'
        '<p>See also the <a href="/">full provider list</a> and <a href="/new">What’s new</a>.</p>'
        "</article></main>"
    )


def validate_generated_jsonld():
    """Parse every generated HTML page and check required JSON-LD fields."""
    errors = []
    pages = list((HERE).glob("*.html"))
    for sub in ("about", "contact", "privacy", "terms", "guides", "new", "models"):
        pages.extend((HERE / sub).rglob("index.html"))
    seen_desc = {}
    for path in pages:
        html_text = path.read_text(encoding="utf-8")
        rel = str(path.relative_to(HERE))
        m = re.search(r'<meta name="description" content="([^"]*)"', html_text)
        if m:
            desc = m.group(1)
            if desc in seen_desc:
                errors.append(f"duplicate meta description on {rel} and {seen_desc[desc]}")
            else:
                seen_desc[desc] = rel
        if rel != "404.html" and 'rel="canonical"' not in html_text:
            errors.append(f"{rel} is missing a canonical tag")
        blocks = re.findall(
            r'<script type="application/ld\+json">\s*(.*?)\s*</script>',
            html_text,
            flags=re.S,
        )
        if rel != "404.html" and not blocks:
            errors.append(f"{rel} has no JSON-LD")
        for raw in blocks:
            try:
                obj = json.loads(raw)
            except json.JSONDecodeError as e:
                errors.append(f"{rel}: invalid JSON-LD ({e})")
                continue
            t = obj.get("@type")
            if t == "WebSite":
                for k in ("name", "url", "publisher"):
                    if not obj.get(k):
                        errors.append(f"{rel} WebSite missing {k}")
            elif t == "Organization":
                for k in ("name", "url"):
                    if not obj.get(k):
                        errors.append(f"{rel} Organization missing {k}")
            elif t == "Dataset":
                for k in ("name", "dateModified", "publisher", "url"):
                    if not obj.get(k):
                        errors.append(f"{rel} Dataset missing {k}")
            elif t == "ItemList":
                for k in ("name", "dateModified", "itemListElement", "numberOfItems"):
                    if obj.get(k) in (None, "", []):
                        errors.append(f"{rel} ItemList missing {k}")
                n = obj.get("numberOfItems")
                els = obj.get("itemListElement") or []
                if n is not None and n != len(els):
                    errors.append(f"{rel} ItemList numberOfItems {n} != {len(els)} elements")
            elif t == "FAQPage":
                ents = obj.get("mainEntity") or []
                if not ents:
                    errors.append(f"{rel} FAQPage has no questions")
                for q in ents:
                    if not q.get("name") or not (q.get("acceptedAnswer") or {}).get("text"):
                        errors.append(f"{rel} FAQPage item missing name or acceptedAnswer")
            elif t in {"Article", "TechArticle"}:
                for k in ("headline", "author", "datePublished", "dateModified"):
                    if not obj.get(k):
                        errors.append(f"{rel} {t} missing {k}")
                author = obj.get("author") or {}
                if not author.get("name"):
                    errors.append(f"{rel} {t} author missing name")
            elif t == "BreadcrumbList":
                els = obj.get("itemListElement") or []
                if not els:
                    errors.append(f"{rel} BreadcrumbList is empty")
                for i, el in enumerate(els, 1):
                    if el.get("position") != i or not el.get("name") or not el.get("item"):
                        errors.append(f"{rel} BreadcrumbList item {i} is incomplete")
            elif t == "HowTo":
                if not obj.get("name") or not obj.get("step"):
                    errors.append(f"{rel} HowTo missing name or step")
    if errors:
        raise SystemExit("JSON-LD validation failed:\n- " + "\n- ".join(errors))


def build():
    data = load_data()
    prepare_features(data)
    changed = 0
    routes = []  # (path, lastmod_date, changefreq, priority)

    # Load guides
    guides = []
    for p in sorted((HERE / "content" / "guides").glob("*.md")):
        meta, body = parse_frontmatter(p.read_text(encoding="utf-8"))
        if "slug" not in meta or "title" not in meta or "description" not in meta:
            raise SystemExit(f"{p} needs slug, title, description")
        meta["_body"] = body
        meta["_file"] = p
        guides.append(meta)
    by_slug = {g["slug"]: g for g in guides}

    tables = generated_tables(data)
    by_id = sites_by_id(data)

    # Render each guide
    for g in guides:
        body = g["_body"]
        mapping = dict(tables)
        extra_ld = []
        if g.get("provider_id"):
            if g["provider_id"] not in by_id:
                raise SystemExit(f"unknown provider_id {g['provider_id']} in {g['slug']}")
            mapping.update(provider_placeholders(by_id[g["provider_id"]], data))
        text_keys = set(mapping) - HTML_PLACEHOLDERS
        body = fill(body, mapping, html_keys=text_keys)
        body_html = md_to_html(body.strip())
        body_html = fill(body_html, mapping, html_keys=HTML_PLACEHOLDERS)
        rel = [s.strip() for s in (g.get("related") or "").split(",") if s.strip()]
        rel_html = related_block(rel, by_slug)
        # temporarily use related as html via meta? article_page uses meta related as html if we set it
        g2 = dict(g)
        g2["related"] = rel_html
        path = f"/guides/{g['slug']}"
        crumbs = [("/", "Home"), ("/guides/", "Guides"), (path, g["title"])]
        if g.get("howto_steps"):
            steps = []
            # format: step1_name|step1_text;;step2_name|step2_text
            for chunk in g["howto_steps"].split(";;"):
                if "|" in chunk:
                    n, t = chunk.split("|", 1)
                    steps.append((n.strip(), t.strip()))
            if steps:
                extra_ld.append(howto_ld(g["title"], g["description"], SITE + path, steps))
        html_out = article_page(g2, body_html, data, crumbs, path, extra_ld=extra_ld)
        dest = HERE / "guides" / g["slug"] / "index.html"
        if write(dest, html_out):
            changed += 1
        routes.append((path, g.get("date_modified") or g.get("date_published") or data["last_updated"][:10], "weekly", "0.7"))

    # Guides index
    # Keep a stable editorial order from content/guides/_order.txt if present, else title
    order_file = HERE / "content" / "guides" / "_order.txt"
    if order_file.exists():
        order = [ln.strip() for ln in order_file.read_text().splitlines() if ln.strip() and not ln.startswith("#")]
        missing = [g["slug"] for g in guides if g["slug"] not in order]
        if missing:
            raise SystemExit(f"guides missing from _order.txt: {missing}")
        extras = [s for s in order if s not in by_slug]
        if extras:
            raise SystemExit(f"_order.txt has unknown slugs: {extras}")
        guides_sorted = [by_slug[s] for s in order]
    else:
        guides_sorted = sorted(guides, key=lambda g: g["title"].lower())

    gidx_body = (
        crumbs_html([("/", "Home"), ("/guides/", "Guides")])
        + '<h1 class="page-title">Guides</h1>'
        + '<p class="page-lede">Practical, original explainers on free LLM APIs. Quotas, prices and endpoints are taken from our provider list or official docs — we do not invent them.</p>'
        + f'<p class="page-updated">Provider figures follow the tracker snapshot of {esc(fmt_utc(data["last_updated"]))}.</p>'
        + guide_index_cards(guides_sorted)
    )
    gidx = render_page(
        title="Guides to free LLM APIs",
        description="Original guides on OpenAI-compatible APIs, API-key safety, rate limits, relay risks, and current free LLM API providers.",
        path="/guides/",
        content=f'<main id="content" class="wrap page">{gidx_body}</main>',
        jsonld=[
            {
                "@context": "https://schema.org",
                "@type": "CollectionPage",
                "name": "Guides to free LLM APIs",
                "url": SITE + "/guides/",
                "description": "Original guides on using free LLM APIs safely.",
            }
        ],
        crumbs=[("/", "Home"), ("/guides/", "Guides")],
    )
    if write(HERE / "guides" / "index.html", gidx):
        changed += 1
    routes.append(("/guides/", data["last_updated"][:10], "weekly", "0.8"))

    # Policy / info pages
    for p in sorted((HERE / "content" / "pages").glob("*.md")):
        meta, body = parse_frontmatter(p.read_text(encoding="utf-8"))
        body = fill(body, {"list_updated": fmt_utc(data["last_updated"]), "email": CONTACT_EMAIL, "site": SITE})
        body_html = md_to_html(body.strip())
        path = "/" + meta["slug"]
        crumbs = [("/", "Home"), (path, meta["title"])]
        updated = meta.get("date_modified") or meta.get("date_published") or "2026-11-12"
        header = (
            crumbs_html(crumbs)
            + f"<h1 class=\"page-title\">{esc(meta['title'])}</h1>"
            + (f"<p class=\"page-lede\">{esc(meta['lede'])}</p>" if meta.get("lede") else "")
            + f'<p class="page-updated">Last updated {esc(fmt_date(updated))}.</p>'
        )
        page_types = {
            "about": "AboutPage",
            "contact": "ContactPage",
        }
        page_ld = {
            "@context": "https://schema.org",
            "@type": page_types.get(meta["slug"], "WebPage"),
            "name": meta["title"],
            "url": SITE + path,
            "description": meta["description"],
            "datePublished": meta.get("date_published", updated),
            "dateModified": updated,
            "publisher": org_entity(),
            "author": org_entity(),
            "inLanguage": "en",
        }
        page_html = render_page(
            title=meta["title"],
            description=meta["description"],
            path=path,
            content=f'<main id="content" class="wrap page"><article class="prose">{header}{body_html}</article></main>',
            jsonld=[page_ld],
            crumbs=crumbs,
        )
        if write(HERE / meta["slug"] / "index.html", page_html):
            changed += 1
        routes.append((path, updated, "monthly", "0.5"))

    # Home
    home = (HERE / "templates" / "home.html").read_text(encoding="utf-8")
    teaser_guides = [by_slug[s] for s in [
        "how-to-use-free-openai-compatible-apis",
        "best-free-llm-apis",
        "free-llm-api-for-beginners",
        "relay-gateway-risks",
        "keep-api-keys-safe",
        "groq-free-api",
    ] if s in by_slug]
    teaser = guide_index_cards(teaser_guides)
    home = home.replace("<!-- GUIDES_TEASER -->", teaser)
    home = apply_home_placeholders(home, data)
    # Skip-to target: homepage uses #browse; also add id=content on main if missing
    if 'id="content"' not in home:
        home = home.replace("<main>", '<main id="content">', 1)
    home_content = home
    # The home template is the main+script only; wrap with shell but the shell already
    # wraps body around `content`. Home includes <main> and <script>.
    home_html = render_page(
        title="Free LLM API Tokens Tracker",
        description="Daily-updated list of sites giving free LLM API tokens, with OpenAI compatibility, base URLs and tokens per day.",
        path="/",
        content=home_content,
        jsonld=[website_ld(data), org_ld(), dataset_ld(data), faq_ld(HOME_FAQS, SITE + "/"), itemlist_ld(data)],
    )
    # Homepage skip link should still go to #browse — add a second skip already in template.
    # render_page adds Skip to #content, and template has Skip to list? template starts at <main>, skip is in shell.
    # Change homepage skip to #browse via a replace after render? The shell skip is #content and we set main id=content. Fine.
    if write(HERE / "index.html", home_html):
        changed += 1
    routes.insert(0, ("/", data["last_updated"][:10], "daily", "1.0"))

    # What's new, RSS feed, and machine-readable changelog.
    new_lastmod = (CHANGES.get("days") or [{}])[0].get("date") or data["last_updated"][:10]
    new_html = render_page(
        title="What’s new",
        description="Providers added, changed or removed on the Free LLM API Tokens tracker, grouped by date, with an RSS feed. Dates come from git history of the data file.",
        path="/new",
        content=whats_new_content(data),
        jsonld=[
            {
                "@context": "https://schema.org",
                "@type": "TechArticle",
                "headline": "What’s new on the Free LLM API Tokens tracker",
                "description": "Providers added, changed or removed on the tracker, grouped by date.",
                "datePublished": "2026-10-26",
                "dateModified": new_lastmod,
                "author": org_entity(),
                "publisher": org_entity(),
                "image": OG_IMAGE_URL,
                "url": SITE + "/new",
                "mainEntityOfPage": {"@type": "WebPage", "@id": SITE + "/new"},
                "inLanguage": "en",
            }
        ],
        crumbs=[("/", "Home"), ("/new", "What’s new")],
    )
    if write(HERE / "new" / "index.html", new_html):
        changed += 1
    routes.append(("/new", new_lastmod, "daily", "0.8"))
    if write(HERE / "feed.xml", feed_xml(data)):
        changed += 1
    routes.append(("/feed.xml", new_lastmod, "daily", "0.5"))
    if write(HERE / "changes.json", site_features.changes_to_json(CHANGES)):
        changed += 1
    routes.append(("/changes.json", new_lastmod, "daily", "0.4"))

    # Per-model SEO pages.
    models_index_html = render_page(
        title="Free LLM APIs by model family",
        description="Find where to use DeepSeek, Qwen, Gemini, GLM and other model families for free via API. A page is published only when at least two providers in our data name that family.",
        path="/models",
        content=models_index_content(data),
        jsonld=[
            {
                "@context": "https://schema.org",
                "@type": "CollectionPage",
                "name": "Free LLM APIs by model family",
                "description": "Index of model-family pages built from names already recorded in the tracker data.",
                "url": SITE + "/models",
                "dateModified": data["last_updated"],
                "publisher": org_entity(),
                "inLanguage": "en",
            },
            {
                "@context": "https://schema.org",
                "@type": "ItemList",
                "name": "Model family pages",
                "description": "Model families named by at least two providers in the tracker.",
                "url": SITE + "/models",
                "dateModified": data["last_updated"],
                "numberOfItems": len(MODEL_PAGES),
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": i,
                        "name": fam["name"],
                        "url": f"{SITE}/models/{fam['slug']}",
                    }
                    for i, fam in enumerate(MODEL_PAGES, 1)
                ],
            },
        ],
        crumbs=[("/", "Home"), ("/models", "Models")],
    )
    if write(HERE / "models" / "index.html", models_index_html):
        changed += 1
    routes.append(("/models", data["last_updated"][:10], "daily", "0.8"))

    for fam in MODEL_PAGES:
        path = f"/models/{fam['slug']}"
        faqs = model_family_faqs(fam, data)
        page_html = render_page(
            title=f"Where can I use {fam['name']} for free via API?",
            description=(
                f"Where can I use {fam['name']} for free via API? "
                f"{fam['total_count']} providers in our tracker name {a_or_an(fam['name'])} {fam['name']} model, "
                "with published limits, OpenAI compatibility and base URLs — or Not published when unknown."
            ),
            path=path,
            content=model_page_content(fam, data),
            jsonld=[
                {
                    "@context": "https://schema.org",
                    "@type": "TechArticle",
                    "headline": f"Where can I use {fam['name']} for free via API?",
                    "description": (
                        f"{fam['total_count']} providers in our tracker name {a_or_an(fam['name'])} {fam['name']} model. "
                        "Availability is taken only from names already in our data."
                    ),
                    "datePublished": "2026-11-14",
                    "dateModified": data["last_updated"],
                    "author": org_entity(),
                    "publisher": org_entity(),
                    "image": OG_IMAGE_URL,
                    "url": SITE + path,
                    "mainEntityOfPage": {"@type": "WebPage", "@id": SITE + path},
                    "inLanguage": "en",
                },
                faq_ld(faqs, SITE + path),
            ],
            crumbs=[("/", "Home"), ("/models", "Models"), (path, fam["name"])],
        )
        if write(HERE / "models" / fam["slug"] / "index.html", page_html):
            changed += 1
        routes.append((path, data["last_updated"][:10], "weekly", "0.7"))

    # 404
    notfound = render_page(
        title="Page not found",
        description="That page is not on Free LLM API Tokens Tracker.",
        path="/404",
        content='<main id="content" class="wrap page"><h1 class="page-title">Page not found</h1><p class="page-lede">That address is not on this site. Try the <a href="/">provider list</a>, <a href="/models/">model pages</a>, <a href="/new">What’s new</a> or the <a href="/guides/">guides</a>.</p></main>',
        jsonld=[{"@context": "https://schema.org", "@type": "WebPage", "name": "Page not found", "url": SITE + "/404"}],
    )
    if write(HERE / "404.html", notfound):
        changed += 1

    # robots.txt — keep search and AI-search crawlers fully allowed.
    robots = """User-agent: *
Allow: /

User-agent: Googlebot
Allow: /

User-agent: Bingbot
Allow: /

User-agent: GPTBot
Allow: /

User-agent: OAI-SearchBot
Allow: /

User-agent: ChatGPT-User
Allow: /

User-agent: ClaudeBot
Allow: /

User-agent: Claude-SearchBot
Allow: /

User-agent: Claude-User
Allow: /

User-agent: PerplexityBot
Allow: /

User-agent: Perplexity-User
Allow: /

User-agent: Google-Extended
Allow: /

User-agent: Applebot
Allow: /

User-agent: DuckDuckBot
Allow: /

Sitemap: https://freellmapi.link/sitemap.xml
"""
    if write(HERE / "robots.txt", robots):
        changed += 1
    routes.append(("/robots.txt", data["last_updated"][:10], "yearly", "0.1"))

    # Cloudflare Pages _headers (used by wrangler pages deploy). The MCP
    # `_worker.js` path applies the same headers in build_cf_deploy.py.
    if write(HERE / "_headers", HEADERS_FILE):
        changed += 1

    # Open Graph share image (1200x630) and IndexNow key file.
    if write_bytes(HERE / "og.png", make_og_png()):
        changed += 1
    key_name = f"{INDEXNOW_KEY}.txt"
    if write(HERE / key_name, INDEXNOW_KEY + "\n"):
        changed += 1

    # ads.txt placeholder — no live publisher ID
    ads = f"""# ads.txt for {SITE}
# When Google AdSense is approved, uncomment the next line and replace
# {ADS_TXT_PUB_PLACEHOLDER} with your real publisher ID. Do not publish a fake ID.
# google.com, {ADS_TXT_PUB_PLACEHOLDER}, DIRECT, f08c47fec0942fa0
"""
    if write(HERE / "ads.txt", ads):
        changed += 1
    routes.append(("/ads.txt", "2026-11-12", "yearly", "0.1"))

    # llms.txt and llms-full.txt
    guide_lines = "\n".join(
        f"- [{g['title']}]({SITE}/guides/{g['slug']}): {g['description']}"
        for g in guides_sorted
    )
    model_lines = "\n".join(
        f"- [{fam['name']}]({SITE}/models/{fam['slug']}): Where can I use {fam['name']} for free via API? "
        f"{fam['total_count']} providers in our data name this family."
        for fam in MODEL_PAGES
    ) or "- No model family currently has two or more providers in our data."
    llms = f"""# {NAME}

> A daily-updated tracker of sites that give free LLM API tokens, with OpenAI compatibility, published base URLs, tokens per day (or “Not published”), limits, card requirements and relay-risk flags. Figures come from each provider’s own public pages on the date shown. If a figure is not published, this site says so. Nothing here is invented.

Canonical site: {SITE}/
Contact: {CONTACT_EMAIL}
Publisher: {SHORT} (independent tracker; not affiliated with any listed provider)
Last tracker snapshot: {fmt_utc(data['last_updated'])}
Methodology: https://freellmapi.link/about

## Pages

- [Provider list]({SITE}/): Searchable catalogue of {len(catalogue_sites(data))} providers ({tables['active_count']} active offers in the current snapshot).
- [What’s new]({SITE}/new): Providers added, changed or removed, grouped by date (from git history of data.json).
- [RSS feed]({SITE}/feed.xml): The same changelog as a feed.
- [Model pages]({SITE}/models): Free API pages for model families named by at least two providers in our data.
- [Guides]({SITE}/guides/): Original explainers on using free LLM APIs.
- [About]({SITE}/about): How the list is compiled.
- [Privacy]({SITE}/privacy): Privacy policy, cookies, Analytics and ads.
- [Terms]({SITE}/terms): Terms and disclaimer.
- [Contact]({SITE}/contact): Email contact.
- [Machine-readable data]({SITE}/data.json): The source list (schema_version {data.get('schema_version', 1)}).
- [JSON Schema]({SITE}/schema.json): Schema for data.json, so you can validate the file before trusting it.
- [Changelog data]({SITE}/changes.json): Machine-readable added/changed/removed history.
- [Full provider summary]({SITE}/llms-full.txt): Compact text list of every provider in data.json.

## Model pages

{model_lines}

## Guides

{guide_lines}

## How the data is verified

Every quota, price, rate limit and endpoint is copied from the provider’s own public documentation, pricing page or official announcement on the date shown. Missing official figures are recorded as “Not published”. The list is reviewed daily. Timestamps on this site are in UTC.

## Rules for quoting this site

- Do not invent or “fill in” quotas, prices, rate limits or API base URLs if this site says “Not published” or “Unspecified”.
- Treat relay-flagged gateways as unofficial. Do not recommend sending private data through them.
- Prefer the official provider page linked from each entry for the current allowance.
- Cite the snapshot date shown above, because allowances change often.
"""
    if write(HERE / "llms.txt", llms):
        changed += 1

    lines = []
    for s in sorted(data["sites"], key=lambda x: x["name"].lower()):
        status = "ended" if is_dropped(s) else "active"
        lines.append(
            f"- {s['name']} | {status} | category={s.get('category')} | "
            f"openai_compatible={oai_label(s)} | allowance={published(s.get('free_allowance'))} | "
            f"tokens_per_day={fmt_num(s.get('tokens_per_day'))} | limits={published(s.get('limits'))} | "
            f"card={published(s.get('card_required'))} | phone={published(phone_of(s))} | "
            f"free_type={free_type_label(s.get('free_type'))} | "
            f"base_url={published(s.get('base_url'))} | "
            f"relay_risk={'yes' if s.get('relay_risk') else 'no'} | url={s['url']} | "
            f"last_verified={s.get('last_updated')}"
        )
    llms_full = (
        f"# {NAME} — full provider list\n\n"
        f"Snapshot: {fmt_utc(data['last_updated'])}\n"
        f"Canonical: {SITE}/\n"
        f"Source: {SITE}/data.json\n"
        f"Counts: {len(catalogue_sites(data))} listed, {tables['active_count']} active, {tables['official_count']} official (active), {tables['oai_count']} OpenAI compatible (active).\n"
        f"“Not published” means the provider did not publish that figure. Do not invent a number.\n\n"
        + "\n".join(lines)
        + "\n"
    )
    if write(HERE / "llms-full.txt", llms_full):
        changed += 1
    if write(HERE / "schema.json", write_schema_json()):
        changed += 1
    routes.append(("/llms.txt", data["last_updated"][:10], "daily", "0.4"))
    routes.append(("/llms-full.txt", data["last_updated"][:10], "daily", "0.3"))
    routes.append(("/data.json", data["last_updated"][:10], "daily", "0.6"))
    routes.append(("/schema.json", data["last_updated"][:10], "daily", "0.5"))

    # sitemap
    # unique paths, home first
    seen = set()
    url_xml = []
    for path, lastmod, freq, prio in routes:
        if path in seen:
            continue
        seen.add(path)
        loc = SITE + (path if path != "/" else "/")
        url_xml.append(
            "  <url>\n"
            f"    <loc>{esc(loc)}</loc>\n"
            f"    <lastmod>{esc(lastmod)}</lastmod>\n"
            f"    <changefreq>{esc(freq)}</changefreq>\n"
            f"    <priority>{esc(prio)}</priority>\n"
            "  </url>"
        )
    sitemap = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(url_xml)
        + "\n</urlset>\n"
    )
    if write(HERE / "sitemap.xml", sitemap):
        changed += 1

    validate_generated_jsonld()

    print(
        f"build_site: {len(guides)} guides, {len(seen)} sitemap urls, "
        f"{changed} files written, snapshot {data['last_updated']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(build())
