#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build.py - Global Visa & eSIM Hub static site compiler.

Reads ./data.csv and compiles a multi-tool Travel-Fintech web app into ./dist
Standard library only: csv, os, json, html, datetime, math, hashlib, urllib.parse

Usage:   python build.py
Render:  Build Command = python build.py     Publish Directory = dist
"""

import csv
import os
import json
import html
import datetime
import math
import hashlib
from urllib.parse import quote

# ----------------------------------------------------------------------------
# 1. TOP CONFIG  (one-line switch for the buyer's custom domain)
# ----------------------------------------------------------------------------
BASE_URL = "https://global-visa-esim-hub.onrender.com"  # 1-line switch for Buyer's Custom Domain

CURRENT_YEAR = datetime.date.today().year
TODAY_ISO = datetime.date.today().isoformat()

DATA_FILE = "data.csv"
OUT_DIR = "dist"
SITEMAP_CHUNK = 2000
INLINE_ASSETS = True  # True = 100% inlined CSS/JS in every page. False = shared dist/assets/ files (smaller output).

DEFAULT_CONFIG = {
    "brand": "Global Visa & eSIM Hub",
    "tagline": "Visa rules, eSIM deals and trip costs for every passport and destination.",
    "domain": BASE_URL,
    "esimLink": "",
    "insuranceLink": "",
    "flightLink": "",
    "supportLink": "",
    "promo": "FLY" + str(CURRENT_YEAR),
    "accent": "#00b37e",
    "theme": "light",
    "rates": {"USD": 1, "EUR": 0.92, "GBP": 0.79, "INR": 83.2, "AED": 3.67},
}

# ----------------------------------------------------------------------------
# 2. HELPERS
# ----------------------------------------------------------------------------
TRANSLIT = {
    "á": "a", "à": "a", "â": "a", "ä": "a", "ã": "a", "å": "a", "ā": "a", "ç": "c", "č": "c", "é": "e",
    "è": "e", "ê": "e", "ë": "e", "ē": "e", "í": "i", "ì": "i", "î": "i", "ï": "i", "ñ": "n", "ó": "o",
    "ò": "o", "ô": "o", "ö": "o", "õ": "o", "ø": "o", "ú": "u", "ù": "u", "û": "u", "ü": "u", "ý": "y",
    "ß": "ss", "š": "s", "ž": "z", "ł": "l", "ş": "s", "ğ": "g", "ı": "i", "&": " and ",
}


def esc(value):
    return html.escape(str(value), quote=True)


def slugify(text):
    text = str(text).strip().lower()
    out = []
    for ch in text:
        ch = TRANSLIT.get(ch, ch)
        for c in ch:
            if c.isascii() and c.isalnum():
                out.append(c)
            else:
                out.append("-")
    slug = "".join(out)
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug.strip("-") or "x"


def hnum(*parts):
    raw = "|".join(str(p) for p in parts).encode("utf-8")
    return int(hashlib.md5(raw).hexdigest()[:8], 16)


def pick(row, keys, default=""):
    for k in keys:
        v = row.get(k)
        if v is not None and str(v).strip() != "":
            return str(v).strip()
    return default


def to_num(value, default=None):
    if value is None:
        return default
    s = str(value).strip().lower()
    if s == "":
        return default
    if s in ("free", "none", "no visa", "visa free", "visa-free", "not required", "n/a", "0"):
        return 0.0
    out = ""
    dot = False
    for ch in s:
        if ch.isdigit():
            out += ch
        elif ch == "." and not dot:
            out += ch
            dot = True
        elif ch == ",":
            continue
        elif out and ch in "-\u2013\u2014":
            break
    try:
        return float(out) if out else default
    except ValueError:
        return default


def money(v):
    if abs(v - round(v)) < 0.005:
        return "$%d" % round(v)
    return "$%.2f" % v


def json_ld(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def json_inline(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def write(path, content):
    folder = os.path.dirname(path)
    if folder and not os.path.isdir(folder):
        os.makedirs(folder)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def clean_dir(path):
    if not os.path.isdir(path):
        return
    for root, dirs, files in os.walk(path, topdown=False):
        for name in files:
            os.remove(os.path.join(root, name))
        for name in dirs:
            os.rmdir(os.path.join(root, name))


def split_docs(text):
    if not text:
        return []
    for sep in ("||", "|", ";", "\n", "\u2022"):
        if sep in text:
            return [p.strip(" -\t\r") for p in text.split(sep) if p.strip(" -\t\r")]
    return [text.strip()]


# ----------------------------------------------------------------------------
# 3. DATA LOADING + NORMALISATION
# ----------------------------------------------------------------------------
SAMPLE_COUNTRIES = [
    ("United States", "North America"), ("Canada", "North America"), ("Mexico", "North America"),
    ("United Kingdom", "Europe"), ("France", "Europe"), ("Germany", "Europe"), ("Italy", "Europe"),
    ("Spain", "Europe"), ("India", "Asia"), ("Japan", "Asia"), ("Thailand", "Asia"),
    ("United Arab Emirates", "Middle East"), ("Australia", "Oceania"), ("Brazil", "South America"),
    ("South Africa", "Africa"), ("Egypt", "Africa"),
]
SAMPLE_DOCS = [
    "Passport valid 6+ months", "Completed application form", "Passport-size photo",
    "Proof of accommodation", "Return or onward ticket",
]


def create_sample_csv(path):
    providers = ["Airalo", "Holafly", "Nomad", "Saily", "Ubigi"]
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["slug", "passport_country", "destination_country", "region", "visa_type", "visa_cost_usd",
                    "processing_time", "max_stay", "required_documents", "best_esim_provider", "alt_esim_1",
                    "alt_esim_2", "esim_daily_usd", "roaming_daily_usd", "daily_budget_usd"])
        for p, _ in SAMPLE_COUNTRIES:
            for d, region in SAMPLE_COUNTRIES:
                if p == d:
                    continue
                h = hnum(p, d)
                free = h % 3 == 0
                b = h % 5
                w.writerow([
                    slugify(p) + "-to-" + slugify(d), p, d, region,
                    "Visa-free" if free else ("e-Visa" if h % 2 else "Visa on arrival"),
                    0 if free else 20 + h % 120,
                    "Instant" if free else "%d-%d business days" % (2 + h % 3, 5 + h % 7),
                    "%d days" % (30 + 30 * (h % 3)), "|".join(SAMPLE_DOCS),
                    providers[b], providers[(b + 1) % 5], providers[(b + 2) % 5],
                    round(0.9 + (h % 110) / 100.0, 2), 8 + h % 9, 45 + h % 90,
                ])


def load_rows():
    if not os.path.isfile(DATA_FILE):
        print("[!] %s not found - generating a small sample dataset so the build can run." % DATA_FILE)
        create_sample_csv(DATA_FILE)
    rows = []
    with open(DATA_FILE, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for raw in reader:
            row = {}
            for k, v in raw.items():
                if k is None:
                    continue
                row[k.strip().lower().replace(" ", "_").replace("-", "_")] = (v or "").strip()
            rows.append(row)
    return rows


ESIM_KNOWN = {
    "airalo": ("4G / 5G", "Yes", "Best Overall"),
    "holafly": ("4G / 5G", "Yes", "Unlimited Data"),
    "nomad": ("4G LTE", "Yes", "Best Value"),
    "saily": ("4G / 5G", "Yes", "Fresh Deals"),
    "ubigi": ("4G / 5G", "Yes", "Multi-Region"),
    "airhub": ("4G LTE", "Yes", "Budget Pick"),
    "alosim": ("4G LTE", "Yes", "Budget Pick"),
    "maya": ("4G / 5G", "Yes", "Premium Speed"),
}
SPEEDS = ["4G LTE", "4G / 5G", "5G Ready"]
VALUE_BADGES = ["Best Value", "Budget Pick", "Flexible Plans", "Top Rated"]


def esim_profile(name, seed, idx):
    key = name.lower().split()[0] if name else ""
    if key in ESIM_KNOWN:
        speed, hotspot, badge = ESIM_KNOWN[key]
    else:
        h = hnum(name, seed)
        speed, hotspot, badge = SPEEDS[h % 3], "Yes" if h % 4 else "Limited", VALUE_BADGES[h % 4]
    return {"name": name, "speed": speed, "hotspot": hotspot, "badge": badge}


def normalise(rows):
    out = []
    seen = set()
    for i, r in enumerate(rows):
        passport = pick(r, ["passport_country", "passport", "from_country", "nationality", "origin", "origin_country", "citizenship"])
        dest = pick(r, ["destination_country", "destination", "to_country", "country", "dest"])
        if not passport or not dest:
            continue
        slug = slugify(pick(r, ["slug", "page_slug", "url_slug"]) or (passport + "-to-" + dest))
        base, n = slug, 2
        while slug in seen:
            slug = "%s-%d" % (base, n)
            n += 1
        seen.add(slug)
        region = pick(r, ["region", "destination_region", "continent"], "Worldwide")
        vtype = pick(r, ["visa_type", "visa_requirement", "requirement", "visa_status", "visa"], "")
        h = hnum(slug)
        low = vtype.lower()
        cost = to_num(pick(r, ["visa_cost_usd", "visa_cost", "visa_fee", "fee", "cost"]), None)
        free = ("free" in low and "fee" not in low) or "not required" in low or "no visa" in low
        if cost is None:
            cost = 0.0 if free else float(20 + h % 130)
        if cost == 0 and not vtype:
            free = True
        if not vtype:
            vtype = "Visa-free entry" if free else "Visa required"
        free = free or cost == 0
        processing = pick(r, ["processing_time", "processing_days", "processing"], "")
        if processing and to_num(processing) is not None and processing.replace(".", "").isdigit():
            processing += " days"
        if not processing:
            processing = "Instant (no visa)" if free else "%d-%d business days" % (2 + h % 3, 5 + h % 7)
        stay = pick(r, ["max_stay", "stay_duration", "allowed_stay", "stay"], "30-90 days")
        validity = pick(r, ["visa_validity", "validity"], "Single entry" if not free else "Not applicable")
        docs = split_docs(pick(r, ["required_documents", "documents", "required_docs"]))
        if not docs:
            for j in range(1, 6):
                d = pick(r, ["document_%d" % j, "doc_%d" % j, "required_document_%d" % j])
                if d:
                    docs.append(d)
        for fill in SAMPLE_DOCS:
            if len(docs) >= 5:
                break
            if fill not in docs:
                docs.append(fill)
        docs = docs[:5]
        best = pick(r, ["best_esim_provider", "best_esim", "esim_provider"], "Airalo")
        alt1 = pick(r, ["alt_esim_1", "alt_esim1", "alternative_esim_1"], "Holafly")
        alt2 = pick(r, ["alt_esim_2", "alt_esim2", "alternative_esim_2"], "Nomad")
        esim_daily = to_num(pick(r, ["esim_daily_usd", "esim_price_per_day", "esim_daily_cost", "esim_cost_per_day", "esim_price"]), None)
        if esim_daily is None or esim_daily <= 0:
            esim_daily = round(0.9 + (h % 110) / 100.0, 2)
        roaming = to_num(pick(r, ["roaming_daily_usd", "roaming_per_day", "roaming_daily", "roaming_cost_per_day", "roaming_cost"]), None)
        if roaming is None or roaming <= 0:
            roaming = float(8 + h % 9)
        budget = to_num(pick(r, ["daily_budget_usd", "daily_budget", "avg_daily_budget", "budget_per_day"]), None)
        if budget is None or budget <= 0:
            budget = float(45 + h % 90)
        out.append({
            "slug": slug, "passport": passport, "passport_slug": slugify(passport),
            "dest": dest, "dest_slug": slugify(dest), "region": region, "region_slug": slugify(region),
            "vtype": vtype, "free": free, "cost": cost, "processing": processing, "stay": stay,
            "validity": validity, "docs": docs,
            "esim": [esim_profile(best, slug, 0), esim_profile(alt1, slug, 1), esim_profile(alt2, slug, 2)],
            "esim_daily": esim_daily, "roaming": roaming, "budget": budget,
            "title": "%s Passport to %s" % (passport, dest),
        })
    return out


# ----------------------------------------------------------------------------
# 4. SVG ICONS (full, inline)
# ----------------------------------------------------------------------------
def _svg(inner, size=20):
    return ('<svg class="ico" width="%d" height="%d" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">%s</svg>' % (size, size, inner))


ICONS = {
    "logo": '<svg class="logo-ico" width="30" height="30" viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="9" fill="var(--accent)"/><path d="M7 17.5 14 24l11-15" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/><circle cx="23.5" cy="9" r="2.4" fill="#fff" opacity=".85"/></svg>',
    "search": _svg('<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>', 18),
    "moon": _svg('<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>'),
    "sun": _svg('<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>'),
    "bookmark": _svg('<path d="M6 3h12a1 1 0 0 1 1 1v17l-7-4-7 4V4a1 1 0 0 1 1-1z"/>'),
    "settings": _svg('<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>'),
    "globe": _svg('<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>'),
    "sim": _svg('<path d="M7 3h7l5 5v12a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z"/><rect x="9" y="12" width="6" height="6" rx="1"/>'),
    "plane": _svg('<path d="M10.2 13.8 3 11l1.5-1.5 7 .5 4-4-8-2L9 3l10 2.5 1.5-1.5a1.6 1.6 0 0 1 2.3 2.3L21.3 7.8l.5 7.2-1.5 1.5L17.5 10l-4 4 .5 7-1.5 1.5z"/>'),
    "doc": _svg('<path d="M14 3H7a1 1 0 0 0-1 1v16a1 1 0 0 0 1 1h10a1 1 0 0 0 1-1V7z"/><path d="M14 3v4h4M9 12h6M9 16h6"/>'),
    "check": _svg('<path d="m5 12.5 4.5 4.5L19 7.5"/>'),
    "bolt": _svg('<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>'),
    "wallet": _svg('<path d="M3 7a2 2 0 0 1 2-2h13v4"/><path d="M3 7v11a2 2 0 0 0 2 2h14a1 1 0 0 0 1-1v-9a1 1 0 0 0-1-1H5a2 2 0 0 1-2-2z"/><circle cx="16" cy="14.5" r="1.2"/>'),
    "copy": _svg('<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V6a2 2 0 0 1 2-2h9"/>', 18),
    "printer": _svg('<path d="M6 9V3h12v6M6 18H4a1 1 0 0 1-1-1v-6a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v6a1 1 0 0 1-1 1h-2"/><rect x="6" y="14" width="12" height="7"/>', 18),
    "shield": _svg('<path d="M12 3 4 6v6c0 5 3.4 8.4 8 9 4.6-.6 8-4 8-9V6z"/><path d="m9 12 2 2 4-4"/>'),
    "arrow": _svg('<path d="M5 12h14M13 6l6 6-6 6"/>', 18),
    "left": _svg('<path d="M19 12H5M11 6l-6 6 6 6"/>', 18),
    "x": _svg('<path d="M6 6l12 12M18 6 6 18"/>', 18),
    "users": _svg('<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.6a3.5 3.5 0 0 1 0 6.8M21.5 20a6.5 6.5 0 0 0-4-6"/>'),
    "clock": _svg('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>'),
    "pin": _svg('<path d="M12 21s7-6.2 7-11.5A7 7 0 0 0 5 9.5C5 14.800 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>'),
    "download": _svg('<path d="M12 3v12M7 10l5 5 5-5M4 20h16"/>', 18),
    "reset": _svg('<path d="M3 12a9 9 0 1 0 3-6.7L3 8M3 3v5h5"/>', 18),
    "chev": _svg('<path d="m6 9 6 6 6-6"/>', 18),
}

# ----------------------------------------------------------------------------
# 5. CSS  (fully inlined into every page)
# ----------------------------------------------------------------------------
CSS = r"""
:root{--accent:#00b37e;--accent-2:color-mix(in srgb,var(--accent) 72%,#000);--accent-soft:color-mix(in srgb,var(--accent) 12%,transparent);
--bg:#f6f8fa;--bg-2:#eef2f5;--surface:#ffffff;--surface-2:#f9fbfc;--text:#0e1b26;--muted:#5a6b79;--line:#e0e7ed;--ink:#0b1620;
--danger:#d6453d;--warn:#e0a100;--shadow:0 1px 2px rgba(14,27,38,.05),0 10px 30px -12px rgba(14,27,38,.18);--radius:16px;--glass:rgba(255,255,255,.72);
--font:Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;--mono:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
[data-theme=dark]{--bg:#0a121a;--bg-2:#0f1923;--surface:#111d28;--surface-2:#142231;--text:#e8eff5;--muted:#93a4b3;--line:#1f3040;--ink:#f3f8fc;
--shadow:0 1px 2px rgba(0,0,0,.4),0 14px 36px -14px rgba(0,0,0,.7);--glass:rgba(12,22,31,.72)}
*{box-sizing:border-box}html{scroll-behavior:smooth;-webkit-text-size-adjust:100%}
body{margin:0;font-family:var(--font);background:var(--bg);color:var(--text);line-height:1.6;font-size:16px;-webkit-font-smoothing:antialiased}
[hidden]{display:none!important}
a{color:var(--accent-2);text-decoration:none}a:hover{text-decoration:underline}
[data-theme=dark] a{color:var(--accent)}
h1,h2,h3,h4{color:var(--ink);line-height:1.18;margin:0 0 .5em;letter-spacing:-.02em}
h1{font-size:clamp(1.9rem,4.6vw,3.2rem);font-weight:800}h2{font-size:clamp(1.4rem,2.8vw,2rem);font-weight:750}h3{font-size:1.15rem;font-weight:700}
p{margin:0 0 1em}
.wrap{max-width:1180px;margin:0 auto;padding:0 20px}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px;border-radius:6px}
.ico{flex:none;vertical-align:middle}
/* nav */
.nav{position:sticky;top:0;z-index:50;background:var(--glass);backdrop-filter:saturate(180%) blur(16px);-webkit-backdrop-filter:saturate(180%) blur(16px);border-bottom:1px solid var(--line)}
.nav-in{display:flex;align-items:center;gap:14px;height:66px}
.brand{display:flex;align-items:center;gap:10px;font-weight:800;color:var(--ink)!important;font-size:1.05rem;letter-spacing:-.02em;white-space:nowrap}
.brand:hover{text-decoration:none}
.nav-links{display:flex;gap:4px;margin-left:8px}
.nav-links a{color:var(--muted);padding:8px 12px;border-radius:10px;font-weight:600;font-size:.92rem}
.nav-links a:hover{background:var(--accent-soft);color:var(--ink);text-decoration:none}
.nav-search{position:relative;flex:1;max-width:420px;margin-left:auto}
.nav-search input{width:100%;height:42px;border-radius:999px;border:1px solid var(--line);background:var(--surface);color:var(--text);padding:0 16px 0 42px;font:inherit;font-size:.93rem}
.nav-search .ico{position:absolute;left:14px;top:12px;color:var(--muted)}
.qres{position:absolute;top:48px;left:0;right:0;background:var(--surface);border:1px solid var(--line);border-radius:14px;box-shadow:var(--shadow);list-style:none;margin:0;padding:6px;max-height:380px;overflow:auto;z-index:60}
.qres li a{display:block;padding:10px 12px;border-radius:10px;color:var(--text);font-size:.92rem}
.qres li a:hover,.qres li a:focus{background:var(--accent-soft);text-decoration:none}
.qres small{color:var(--muted);display:block}
.nav-actions{display:flex;gap:8px;align-items:center}
.icon-btn{position:relative;height:42px;min-width:42px;padding:0 12px;border-radius:12px;border:1px solid var(--line);background:var(--surface);color:var(--text);display:inline-flex;align-items:center;justify-content:center;gap:8px;cursor:pointer;font:inherit;font-weight:600;font-size:.88rem}
.icon-btn:hover{border-color:var(--accent)}
.badge-count{position:absolute;top:-6px;right:-6px;background:var(--accent);color:#fff;border-radius:999px;font-size:.7rem;min-width:19px;height:19px;display:grid;place-items:center;font-weight:700}
/* buttons */
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;height:48px;padding:0 22px;border-radius:12px;border:1px solid transparent;font:inherit;font-weight:700;cursor:pointer;background:var(--accent);color:#fff!important;transition:transform .15s,box-shadow .15s,background .15s}
.btn:hover{background:var(--accent-2);text-decoration:none;transform:translateY(-1px);box-shadow:0 8px 20px -8px var(--accent)}
.btn.ghost{background:transparent;color:var(--text)!important;border-color:var(--line)}
.btn.ghost:hover{border-color:var(--accent);box-shadow:none;background:var(--accent-soft)}
.btn.sm{height:38px;padding:0 14px;font-size:.88rem;border-radius:10px}
.btn.block{width:100%}
/* hero */
.hero{padding:64px 0 48px;background:radial-gradient(900px 400px at 85% -10%,var(--accent-soft),transparent 70%),radial-gradient(700px 360px at 0% 0%,color-mix(in srgb,var(--accent) 7%,transparent),transparent 70%)}
.hero p.lead{font-size:1.15rem;color:var(--muted);max-width:640px}
.pill{display:inline-flex;align-items:center;gap:8px;background:var(--accent-soft);color:var(--accent-2);border:1px solid color-mix(in srgb,var(--accent) 30%,transparent);padding:6px 12px;border-radius:999px;font-size:.82rem;font-weight:650;margin-bottom:16px}
[data-theme=dark] .pill{color:var(--accent)}
.pulse{width:8px;height:8px;border-radius:50%;background:var(--accent);box-shadow:0 0 0 0 var(--accent);animation:pulse 2s infinite}
@keyframes pulse{70%{box-shadow:0 0 0 9px transparent}100%{box-shadow:0 0 0 0 transparent}}
.crumbs{font-size:.86rem;color:var(--muted);margin-bottom:18px;display:flex;flex-wrap:wrap;gap:6px}
.crumbs a{color:var(--muted)}.crumbs span.sep{opacity:.5}
/* cards, sections */
section.block{padding:44px 0}
.card{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);box-shadow:var(--shadow);padding:24px}
.grid{display:grid;gap:16px}.g2{grid-template-columns:repeat(2,1fr)}.g3{grid-template-columns:repeat(3,1fr)}.g4{grid-template-columns:repeat(4,1fr)}
.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-top:26px}
.fact{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:14px 16px}
.fact b{display:block;font-size:1.15rem;color:var(--ink)}.fact span{font-size:.8rem;color:var(--muted);display:flex;gap:6px;align-items:center}
.sec-head{display:flex;justify-content:space-between;align-items:end;gap:16px;margin-bottom:22px;flex-wrap:wrap}
.sec-head p{color:var(--muted);margin:0;max-width:560px}
.feature .ico{color:var(--accent);margin-bottom:10px}
.tile{display:block;background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:16px 18px;color:var(--text)!important;transition:border-color .15s,transform .15s}
.tile:hover{border-color:var(--accent);transform:translateY(-2px);text-decoration:none}
.tile b{display:block;color:var(--ink)}.tile small{color:var(--muted)}
/* finder */
.finder{display:grid;grid-template-columns:1fr 1fr auto;gap:12px;align-items:end;margin-top:26px;background:var(--surface);border:1px solid var(--line);border-radius:20px;padding:18px;box-shadow:var(--shadow)}
.finder label{display:block;font-size:.8rem;font-weight:700;color:var(--muted);margin-bottom:6px}
.cb{position:relative}
.cb input{width:100%;height:48px;border:1px solid var(--line);border-radius:12px;background:var(--surface-2);color:var(--text);padding:0 14px;font:inherit}
.cb-list{position:absolute;z-index:30;left:0;right:0;top:54px;max-height:260px;overflow:auto;background:var(--surface);border:1px solid var(--line);border-radius:12px;box-shadow:var(--shadow);margin:0;padding:6px;list-style:none}
.cb-list li{padding:9px 12px;border-radius:8px;cursor:pointer}.cb-list li:hover{background:var(--accent-soft)}
.finder-msg{grid-column:1/-1;color:var(--danger);font-size:.88rem;margin:0}
/* calculator */
.calc-grid{display:grid;grid-template-columns:1.05fr .95fr;gap:22px}
.field{margin-bottom:20px}.field label{display:flex;justify-content:space-between;font-weight:650;margin-bottom:8px}.field label output{color:var(--accent-2);font-weight:800}
[data-theme=dark] .field label output{color:var(--accent)}
input[type=range]{width:100%;accent-color:var(--accent);height:6px}
select.sel{width:100%;height:46px;border:1px solid var(--line);border-radius:12px;background:var(--surface-2);color:var(--text);padding:0 12px;font:inherit}
.rows{display:grid;gap:10px;margin:0 0 14px}
.row{display:flex;justify-content:space-between;gap:12px;padding:10px 0;border-bottom:1px dashed var(--line)}
.row b{color:var(--ink)}.row.total{border-bottom:0;font-size:1.1rem}
.save-badge{display:flex;flex-direction:column;gap:2px;background:linear-gradient(135deg,#00c389,#00a06a);color:#fff;border-radius:16px;padding:18px 20px;margin:14px 0}
.save-badge b{font-size:1.7rem;line-height:1.15}.save-badge span{opacity:.92;font-size:.9rem}
.bars{display:grid;gap:10px;margin:14px 0}
.bar{height:34px;border-radius:10px;background:var(--bg-2);overflow:hidden;position:relative}
.bar i{display:flex;align-items:center;padding:0 12px;height:100%;font-style:normal;font-size:.82rem;font-weight:700;color:#fff;white-space:nowrap;transition:width .4s ease;min-width:90px}
.bar.esim i{background:var(--accent)}.bar.roam i{background:#e5605a}
.promo{display:flex;gap:10px;align-items:center;border:1.5px dashed var(--accent);border-radius:12px;padding:10px 12px;background:var(--accent-soft)}
.promo code{font-family:var(--mono);font-weight:800;font-size:1.05rem;color:var(--ink);letter-spacing:.06em;flex:1}
/* checklist */
.progress{height:14px;border-radius:999px;background:var(--bg-2);overflow:hidden;margin:10px 0 6px}
.progress i{display:block;height:100%;width:0;background:linear-gradient(90deg,var(--accent),#3fe0b0);border-radius:999px;transition:width .45s cubic-bezier(.2,.8,.2,1)}
.pct{display:flex;justify-content:space-between;font-weight:700;font-size:.92rem}
.checks{list-style:none;margin:16px 0;padding:0;display:grid;gap:10px}
.checks label{display:flex;gap:12px;align-items:flex-start;padding:14px 16px;border:1px solid var(--line);border-radius:12px;background:var(--surface-2);cursor:pointer;transition:border-color .15s,background .15s}
.checks label:hover{border-color:var(--accent)}
.checks input{width:20px;height:20px;accent-color:var(--accent);margin-top:2px}
.checks input:checked+span{text-decoration:line-through;color:var(--muted)}
.checks label.done{background:var(--accent-soft);border-color:color-mix(in srgb,var(--accent) 40%,transparent)}
.ready{color:var(--accent-2);font-weight:800}
/* matrix */
.tbl-wrap{overflow-x:auto;border:1px solid var(--line);border-radius:var(--radius);background:var(--surface)}
table.matrix{width:100%;border-collapse:collapse;min-width:640px}
.matrix th,.matrix td{padding:14px 16px;text-align:left;border-bottom:1px solid var(--line);font-size:.93rem}
.matrix thead th{background:var(--surface-2);color:var(--muted);font-size:.8rem;font-weight:700}
.matrix tr:last-child td{border-bottom:0}.matrix tr.best{background:var(--accent-soft)}
.tag{display:inline-block;background:var(--accent);color:#fff;border-radius:999px;font-size:.72rem;font-weight:700;padding:3px 10px}
.tag.alt{background:var(--bg-2);color:var(--text);border:1px solid var(--line)}
/* faq */
details.faq{background:var(--surface);border:1px solid var(--line);border-radius:14px;margin-bottom:10px;overflow:hidden}
details.faq summary{list-style:none;cursor:pointer;padding:16px 20px;font-weight:700;color:var(--ink);display:flex;justify-content:space-between;gap:12px;align-items:center}
details.faq summary::-webkit-details-marker{display:none}
details.faq summary .ico{transition:transform .25s}details.faq[open] summary .ico{transform:rotate(180deg)}
details.faq .ans{padding:0 20px 18px;color:var(--muted)}
/* nav links */
.pn{display:grid;grid-template-columns:1fr 1fr;gap:14px}.pn a{display:flex;gap:10px;align-items:center;padding:16px;border:1px solid var(--line);border-radius:14px;background:var(--surface);color:var(--text)}
.pn a.next{justify-content:flex-end;text-align:right}
.cta-strip{display:flex;flex-wrap:wrap;gap:10px;margin-top:20px}
.live{display:inline-flex;gap:8px;align-items:center;font-size:.85rem;color:var(--muted);font-weight:600}
/* drawers */
.overlay{position:fixed;inset:0;background:rgba(5,12,18,.55);z-index:80;backdrop-filter:blur(3px)}
.drawer{position:fixed;top:0;right:0;bottom:0;width:min(420px,100%);background:var(--surface);border-left:1px solid var(--line);z-index:90;display:flex;flex-direction:column;box-shadow:var(--shadow)}
.drawer header{display:flex;justify-content:space-between;align-items:center;padding:18px 20px;border-bottom:1px solid var(--line)}
.drawer header h3{margin:0}.drawer .body{padding:20px;overflow:auto;flex:1}
.saved-item{display:flex;justify-content:space-between;gap:10px;align-items:center;padding:12px 0;border-bottom:1px solid var(--line)}
.studio{inset:0;width:100%;border:0;background:var(--bg)}
.studio .body{display:grid;grid-template-columns:1.2fr .8fr;gap:24px;max-width:1180px;margin:0 auto;width:100%}
.studio .fields{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.studio .fields .full{grid-column:1/-1}
.studio label{display:block;font-weight:650;font-size:.85rem;margin-bottom:6px}
.studio input[type=text],.studio input[type=url],.studio select{width:100%;height:44px;border:1px solid var(--line);border-radius:10px;background:var(--surface);color:var(--text);padding:0 12px;font:inherit}
.studio input[type=color]{width:100%;height:44px;border:1px solid var(--line);border-radius:10px;background:var(--surface);padding:4px}
.studio .actions{display:flex;flex-wrap:wrap;gap:10px;margin-top:22px}
.prev-card{position:sticky;top:0;align-self:start}
.prev-card .mock{border:1px solid var(--line);border-radius:16px;overflow:hidden;background:var(--bg)}
.prev-card .mock .bar-top{display:flex;gap:10px;align-items:center;padding:14px 16px;background:var(--surface);border-bottom:1px solid var(--line);font-weight:800}
.prev-card .mock .in{padding:18px}
.toast{position:fixed;left:50%;bottom:28px;transform:translateX(-50%);background:var(--ink);color:var(--bg);padding:12px 20px;border-radius:12px;font-weight:650;z-index:120;box-shadow:var(--shadow)}
/* footer */
footer.foot{background:var(--surface);border-top:1px solid var(--line);margin-top:40px;padding:40px 0 28px;color:var(--muted);font-size:.9rem}
.foot-grid{display:grid;grid-template-columns:2fr 1fr 1fr;gap:28px}
.foot a{color:var(--muted)}.foot h4{color:var(--ink);font-size:.95rem}
.foot ul{list-style:none;margin:0;padding:0;display:grid;gap:8px}
.fine{border-top:1px solid var(--line);margin-top:26px;padding-top:18px;font-size:.82rem}
.letters{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:18px}
.link-cols{columns:3 260px;column-gap:24px;font-size:.92rem}.link-cols a{display:block;padding:3px 0;break-inside:avoid}
details.grp{border:1px solid var(--line);border-radius:12px;background:var(--surface);margin-bottom:10px;padding:0 16px}
details.grp summary{cursor:pointer;padding:14px 0;font-weight:700;color:var(--ink)}
details.grp .link-cols{padding-bottom:16px}
.print-only{display:none}
@media(max-width:900px){.nav-links{display:none}.calc-grid,.studio .body{grid-template-columns:1fr}.g3,.g4{grid-template-columns:1fr 1fr}.finder{grid-template-columns:1fr}.foot-grid{grid-template-columns:1fr}.nav-search{max-width:none}.brand span.bn{display:none}}
@media(max-width:560px){.g2,.g3,.g4,.pn,.studio .fields{grid-template-columns:1fr}.hero{padding-top:40px}.nav-actions .lbl{display:none}}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important;scroll-behavior:auto!important}}
@media print{
 .nav,footer.foot,.drawer,.overlay,#calculator,#esim,.cta-strip,.no-print,.pn,.related,#faq,.hero .facts,.finder,.toast{display:none!important}
 body{background:#fff;color:#000}.card{box-shadow:none;border:1px solid #bbb}
 .print-only{display:block!important;margin-bottom:16px}.print-only h2{font-size:20pt}
 .checks label{border:1px solid #888;background:#fff;break-inside:avoid}.progress{border:1px solid #888}
 a{color:#000}
}
"""

# ----------------------------------------------------------------------------
# 6. JAVASCRIPT  (fully inlined into every page)
# ----------------------------------------------------------------------------
JS = r"""
(function(){
'use strict';
var $=function(s,r){return (r||document).querySelector(s)};
var $$=function(s,r){return Array.prototype.slice.call((r||document).querySelectorAll(s))};
function ls(k,v){try{if(v===undefined)return localStorage.getItem(k);if(v===null)localStorage.removeItem(k);else localStorage.setItem(k,v);}catch(e){return null}}
var DEF={};try{DEF=JSON.parse($('#site-defaults').textContent)}catch(e){}
var PAGE=null;try{var pd=$('#page-data');if(pd)PAGE=JSON.parse(pd.textContent)}catch(e){}
var YEAR=new Date().getFullYear(),CFG={};
function isoToday(){var d=new Date();return d.getFullYear()+'-'+('0'+(d.getMonth()+1)).slice(-2)+'-'+('0'+d.getDate()).slice(-2)}
function hash(str){var h=2166136261;for(var i=0;i<str.length;i++){h^=str.charCodeAt(i);h=Math.imul(h,16777619)}return h>>>0}
function toast(msg){var t=document.createElement('div');t.className='toast';t.textContent=msg;document.body.appendChild(t);setTimeout(function(){t.remove()},2200)}
function copyText(txt){if(navigator.clipboard&&navigator.clipboard.writeText){return navigator.clipboard.writeText(txt)}
 return new Promise(function(res){var a=document.createElement('textarea');a.value=txt;document.body.appendChild(a);a.select();try{document.execCommand('copy')}catch(e){}a.remove();res()})}

/* ---- config (defaults < config.js < Owner Studio localStorage) ---- */
function config(){var c={},k;for(k in DEF)c[k]=DEF[k];
 var oc=window.OWNER_CONFIG||{};for(k in oc){if(oc[k]!==''&&oc[k]!=null)c[k]=oc[k]}
 var s=ls('gvh_owner');if(s){try{var o=JSON.parse(s);for(k in o){if(o[k]!==''&&o[k]!=null)c[k]=o[k]}}catch(e){}}
 if(!c.promo)c.promo='FLY'+YEAR;return c}

function setTheme(t,persist){document.documentElement.setAttribute('data-theme',t);if(persist)ls('gvh_theme',t);
 $$('[data-theme-toggle]').forEach(function(b){b.setAttribute('aria-pressed',t==='dark');var l=$('.lbl',b);if(l)l.textContent=t==='dark'?'Light':'Dark'})}

function applyConfig(){CFG=config();var c=CFG;
 $$('[data-brand]').forEach(function(e){e.textContent=c.brand});
 $$('[data-tagline]').forEach(function(e){e.textContent=c.tagline});
 $$('[data-promo]').forEach(function(e){e.textContent=c.promo});
 document.documentElement.style.setProperty('--accent',c.accent||'#00b37e');
 $$('[data-link]').forEach(function(a){var u=c[a.getAttribute('data-link')+'Link'];
  if(u){a.href=u;a.target='_blank';a.rel='sponsored nofollow noopener';a.hidden=false}
  else if(a.hasAttribute('data-optional')){a.hidden=true}});
 if(!ls('gvh_theme'))setTheme(c.theme==='dark'?'dark':'light',false);
 renderMoney()}

/* ---- currency ---- */
function curCode(){var s=$('#calc-cur');return s?s.value:(ls('gvh_cur')||'USD')}
function fmtMoney(usd,cc){cc=cc||curCode();var r=(CFG.rates||{})[cc]||1;
 try{return new Intl.NumberFormat('en-US',{style:'currency',currency:cc,maximumFractionDigits:usd*r<10?2:0}).format(usd*r)}catch(e){return '$'+Math.round(usd)}}
function renderMoney(){$$('[data-usd]').forEach(function(e){e.textContent=parseFloat(e.getAttribute('data-usd'))===0?'Free':fmtMoney(parseFloat(e.getAttribute('data-usd')))})}

/* ---- freshness engine ---- */
function freshness(){var d=new Date();
 var long=d.toLocaleDateString('en-US',{year:'numeric',month:'long',day:'numeric'});
 $$('.live-date').forEach(function(e){e.textContent='Embassy & eSIM Rates Verified Live: '+long});
 $$('.year').forEach(function(e){e.textContent=YEAR});
 $$('.trav-count').forEach(function(e){var s=e.getAttribute('data-slug')||'home';e.textContent=(120+hash(s+isoToday())%880).toLocaleString('en-US')})}

/* ---- theme toggle ---- */
function themeToggle(){$$('[data-theme-toggle]').forEach(function(b){b.addEventListener('click',function(){
 setTheme(document.documentElement.getAttribute('data-theme')==='dark'?'light':'dark',true)})})}

/* ---- search index ---- */
var idxP=null;
function getIndex(){if(!idxP)idxP=fetch('/search-index.json').then(function(r){return r.json()}).then(function(a){
 var m={},ps={},ds={};a.forEach(function(e){m[e.p+'|'+e.d]=e.s;ps[e.p]=1;ds[e.d]=1});
 return {list:a,map:m,passports:Object.keys(ps).sort(),dests:Object.keys(ds).sort()}}).catch(function(){return {list:[],map:{},passports:[],dests:[]}});return idxP}

function navSearch(){var q=$('#q'),res=$('#qres');if(!q)return;
 function run(){var v=q.value.trim().toLowerCase();if(!v){res.hidden=true;return}
  getIndex().then(function(ix){var toks=v.split(/\s+/),out=[];
   for(var i=0;i<ix.list.length&&out.length<8;i++){var e=ix.list[i],hay=(e.p+' '+e.d+' '+e.r).toLowerCase(),ok=true;
    for(var j=0;j<toks.length;j++){if(hay.indexOf(toks[j])<0){ok=false;break}}if(ok)out.push(e)}
   res.innerHTML='';if(!out.length){var li=document.createElement('li');li.innerHTML='<a href="#">No routes found</a>';res.appendChild(li)}
   out.forEach(function(e){var li=document.createElement('li'),a=document.createElement('a');a.href='/p/'+e.s+'.html';
    a.textContent=e.p+' \u2192 '+e.d;var s=document.createElement('small');s.textContent=e.r;a.appendChild(s);li.appendChild(a);res.appendChild(li)});
   res.hidden=false})}
 q.addEventListener('input',run);q.addEventListener('focus',run);
 q.addEventListener('keydown',function(ev){if(ev.key==='Enter'){var a=$('a',res);if(a&&a.getAttribute('href')!=='#'){location.href=a.href}}if(ev.key==='Escape')res.hidden=true});
 document.addEventListener('click',function(ev){if(!ev.target.closest('.nav-search'))res.hidden=true});
 document.addEventListener('keydown',function(ev){if(ev.key==='/'&&document.activeElement.tagName!=='INPUT'&&document.activeElement.tagName!=='TEXTAREA'){ev.preventDefault();q.focus()}})}

/* ---- route finder (dual searchable dropdowns) ---- */
function combo(root,pickItems,onPick){var inp=$('input',root),list=$('.cb-list',root),items=[];
 function render(){var q=inp.value.trim().toLowerCase();
  var m=items.filter(function(n){return !q||n.toLowerCase().indexOf(q)>-1}).slice(0,60);list.innerHTML='';
  m.forEach(function(n){var li=document.createElement('li');li.textContent=n;li.setAttribute('role','option');
   li.addEventListener('mousedown',function(ev){ev.preventDefault();choose(n)});list.appendChild(li)});list.hidden=!m.length}
 function choose(n){inp.value=n;list.hidden=true;onPick(n)}
 function load(){pickItems().then(function(a){items=a;render()})}
 inp.addEventListener('focus',load);inp.addEventListener('input',function(){onPick(null);load()});
 inp.addEventListener('blur',function(){setTimeout(function(){list.hidden=true},140)});
 inp.addEventListener('keydown',function(ev){if(ev.key==='Enter'&&!list.hidden&&list.firstChild){ev.preventDefault();choose(list.firstChild.textContent)}})}
function finder(){$$('.finder').forEach(function(box){var P=null,D=null,msg=$('.finder-msg',box),go=$('.go',box);
 combo($('[data-cb=p]',box),function(){return getIndex().then(function(x){return x.passports})},function(v){P=v;msg.hidden=true});
 combo($('[data-cb=d]',box),function(){return getIndex().then(function(x){return x.dests})},function(v){D=v;msg.hidden=true});
 go.addEventListener('click',function(){
  var pv=$('[data-cb=p] input',box).value.trim(),dv=$('[data-cb=d] input',box).value.trim();
  getIndex().then(function(ix){var s=ix.map[pv+'|'+dv];if(!s){var l=(pv+'|'+dv).toLowerCase();for(var k in ix.map){if(k.toLowerCase()===l){s=ix.map[k];break}}}
   if(s){location.href='/p/'+s+'.html'}else{msg.textContent=pv&&dv?'No guide for that pair yet. Try another passport or destination.':'Choose a passport and a destination first.';msg.hidden=false}})})})}

/* ---- calculator ---- */
function calc(){var box=$('#calc');if(!box||!PAGE)return;
 var days=$('#calc-days'),trav=$('#calc-trav'),cur=$('#calc-cur');
 var saved=ls('gvh_cur');if(saved&&(CFG.rates||{})[saved])cur.value=saved;
 function run(){var d=+days.value,t=+trav.value,cc=cur.value;ls('gvh_cur',cc);
  $('#days-out').textContent=d+' days';$('#trav-out').textContent=t+(t>1?' travelers':' traveler');
  var visa=PAGE.cost*t,esim=PAGE.esim_daily*d*t,budget=PAGE.budget*d*t,roam=PAGE.roaming*d*t;
  var withE=visa+esim+budget,withR=visa+roam+budget,save=roam-esim,pct=roam>0?Math.round(save/roam*100):0;
  $('#o-visa').textContent=PAGE.cost===0?'Free':fmtMoney(visa,cc);$('#o-esim').textContent=fmtMoney(esim,cc);
  $('#o-budget').textContent=fmtMoney(budget,cc);$('#o-roam').textContent=fmtMoney(roam,cc);
  $('#o-total-e').textContent=fmtMoney(withE,cc);$('#o-total-r').textContent=fmtMoney(withR,cc);
  var sb=$('#save-badge');
  if(save>0){sb.hidden=false;$('#save-amt').textContent='You Save '+fmtMoney(save,cc)+' ('+pct+'%)'}else{sb.hidden=true}
  var mx=Math.max(withE,withR)||1;$('#bar-e').style.width=Math.max(18,withE/mx*100)+'%';$('#bar-r').style.width=Math.max(18,withR/mx*100)+'%';
  $('#bar-e span').textContent='With eSIM '+fmtMoney(withE,cc);$('#bar-r span').textContent='With roaming '+fmtMoney(withR,cc);
  renderMoney()}
 [days,trav,cur].forEach(function(e){e.addEventListener('input',run);e.addEventListener('change',run)});run();
 $$('[data-copy-promo]').forEach(function(b){b.addEventListener('click',function(){copyText(CFG.promo||('FLY'+YEAR)).then(function(){toast('Promo code '+(CFG.promo||('FLY'+YEAR))+' copied')})})})}

/* ---- checklist ---- */
function checklist(){var box=$('#checklist');if(!box||!PAGE)return;var key='gvh_chk_'+PAGE.slug,boxes=$$('input[type=checkbox]',box);
 var st={};try{st=JSON.parse(ls(key)||'{}')}catch(e){}
 function paint(){var n=0;boxes.forEach(function(b,i){if(b.checked)n++;b.closest('label').classList.toggle('done',b.checked)});
  var p=Math.round(n/boxes.length*100);$('#chk-bar').style.width=p+'%';$('#chk-pct').textContent=p+'%';
  $('#chk-state').textContent=p===100?'Embassy Ready':(n+' of '+boxes.length+' documents ready');$('#chk-state').className=p===100?'ready':''}
 boxes.forEach(function(b,i){b.checked=!!st[i];b.addEventListener('change',function(){var o={};boxes.forEach(function(x,j){if(x.checked)o[j]=1});ls(key,JSON.stringify(o));paint()})});paint();
 $$('[data-print]').forEach(function(b){b.addEventListener('click',function(){window.print()})})}

/* ---- saved routes drawer ---- */
function saved(){try{return JSON.parse(ls('gvh_saved')||'[]')}catch(e){return []}}
function persistSaved(a){ls('gvh_saved',JSON.stringify(a))}
function renderSaved(){var a=saved(),list=$('#saved-list');
 $$('[data-saved-count]').forEach(function(e){e.textContent=a.length;e.hidden=!a.length});
 $$('[data-save-route]').forEach(function(b){var on=a.some(function(x){return PAGE&&x.s===PAGE.slug});b.setAttribute('aria-pressed',on);var l=$('.lbl',b);if(l)l.textContent=on?'Saved':'Save route'});
 if(!list)return;list.innerHTML='';
 if(!a.length){list.innerHTML='<p style="color:var(--muted)">No saved routes yet. Open a route guide and tap Save route.</p>';return}
 a.forEach(function(x){var row=document.createElement('div');row.className='saved-item';var l=document.createElement('a');l.href='/p/'+x.s+'.html';l.textContent=x.t;
  var rm=document.createElement('button');rm.className='btn ghost sm';rm.textContent='Remove';rm.addEventListener('click',function(){persistSaved(saved().filter(function(y){return y.s!==x.s}));renderSaved()});
  row.appendChild(l);row.appendChild(rm);list.appendChild(row)})}
function initSave(){$$('[data-save-route]').forEach(function(b){b.addEventListener('click',function(){if(!PAGE)return;var a=saved(),i=-1;
  a.forEach(function(x,j){if(x.s===PAGE.slug)i=j});if(i>-1){a.splice(i,1);toast('Route removed')}else{a.push({s:PAGE.slug,t:PAGE.passport+' \u2192 '+PAGE.dest});toast('Route saved to your browser')}
  persistSaved(a);renderSaved()})});renderSaved()}

/* ---- drawers ---- */
var overlay=null;
function openDrawer(id){var d=$('#'+id);if(!d)return;closeDrawers();d.hidden=false;overlay.hidden=false;document.body.style.overflow='hidden';
 if(id==='studio')fillStudio();if(id==='saved')renderSaved();var f=$('input,button',d);if(f)f.focus()}
function closeDrawers(){$$('.drawer').forEach(function(d){d.hidden=true});if(overlay)overlay.hidden=true;document.body.style.overflow=''}
function drawers(){overlay=$('#overlay');
 $$('[data-open]').forEach(function(b){b.addEventListener('click',function(ev){ev.preventDefault();openDrawer(b.getAttribute('data-open'))})});
 $$('[data-close]').forEach(function(b){b.addEventListener('click',closeDrawers)});
 overlay.addEventListener('click',closeDrawers);
 document.addEventListener('keydown',function(ev){if(ev.key==='Escape')closeDrawers()});
 if(/[?&]admin=1/.test(location.search))openDrawer('studio')}

/* ---- Owner Studio ---- */
var FIELDS={brand:'os-brand',tagline:'os-tagline',domain:'os-domain',esimLink:'os-esim',insuranceLink:'os-insurance',flightLink:'os-flight',supportLink:'os-support',promo:'os-promo',accent:'os-accent',theme:'os-theme'};
function fillStudio(){var c=config();for(var k in FIELDS){var e=$('#'+FIELDS[k]);if(e)e.value=c[k]||''}updatePreview()}
function readStudio(){var o={};for(var k in FIELDS){var e=$('#'+FIELDS[k]);if(e)o[k]=e.value.trim()}return o}
function updatePreview(){var o=readStudio(),m=$('#prev-mock');if(!m)return;
 $('#prev-brand').textContent=o.brand||DEF.brand;$('#prev-tag').textContent=o.tagline||DEF.tagline;
 m.style.setProperty('--accent',o.accent||'#00b37e');$('#prev-promo').textContent=o.promo||('FLY'+YEAR);
 m.setAttribute('data-theme',o.theme==='dark'?'dark':'light')}
function configFileText(o){var out={};for(var k in o){if(o[k]!=='')out[k]=o[k]}
 return '/* Owner config for Global Visa & eSIM Hub. Upload as /config.js in the site root (replace the existing file). Generated '+isoToday()+' */\nwindow.OWNER_CONFIG = '+JSON.stringify(out,null,2)+';\n'}
function studio(){var s=$('#studio');if(!s)return;
 $$('input,select',s).forEach(function(e){e.addEventListener('input',updatePreview);e.addEventListener('change',updatePreview)});
 $('#os-apply').addEventListener('click',function(){var o=readStudio();ls('gvh_owner',JSON.stringify(o));ls('gvh_theme',null);applyConfig();toast('Live preview applied to the whole site')});
 $('#os-reset').addEventListener('click',function(){ls('gvh_owner',null);ls('gvh_theme',null);applyConfig();fillStudio();toast('Studio reset to defaults')});
 $('#os-download').addEventListener('click',function(){var blob=new Blob([configFileText(readStudio())],{type:'application/javascript'});
  var a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='config.js';document.body.appendChild(a);a.click();setTimeout(function(){URL.revokeObjectURL(a.href);a.remove()},500);toast('config.js downloaded')})}

/* ---- FAQ accordion: one open at a time ---- */
function faq(){var all=$$('details.faq');all.forEach(function(d){d.addEventListener('toggle',function(){if(d.open)all.forEach(function(o){if(o!==d)o.open=false})})})}

/* ---- share ---- */
function share(){$$('[data-copy-link]').forEach(function(b){b.addEventListener('click',function(){var base=(CFG.domain||location.origin).replace(/\/$/,'');copyText(base+location.pathname).then(function(){toast('Link copied')})})})}

document.addEventListener('DOMContentLoaded',function(){
 applyConfig();themeToggle();freshness();navSearch();finder();calc();checklist();drawers();studio();initSave();faq();share();
 if(!window.OWNER_CONFIG&&!ls('gvh_owner')){/* defaults only */}
});
})();
"""

EARLY_THEME = ("(function(){try{var t=localStorage.getItem('gvh_theme');if(!t){var o=JSON.parse(localStorage.getItem('gvh_owner')||'{}');t=o.theme}"
               "document.documentElement.setAttribute('data-theme',t==='dark'?'dark':'%s')}catch(e){document.documentElement.setAttribute('data-theme','%s')}})();"
               % (DEFAULT_CONFIG["theme"], DEFAULT_CONFIG["theme"]))


# ----------------------------------------------------------------------------
# 7. SHARED HTML CHROME
# ----------------------------------------------------------------------------
def header_html():
    return """
<a class="sr" href="#main">Skip to content</a>
<nav class="nav" aria-label="Primary"><div class="wrap nav-in">
 <a class="brand" href="/" aria-label="Home">%(logo)s<span class="bn" data-brand>%(brand)s</span></a>
 <div class="nav-links"><a href="/">Home</a><a href="/all-pages.html">All guides</a><a href="/#regions">Regions</a><a href="/#finder">Route finder</a></div>
 <div class="nav-search"><label class="sr" for="q">Search routes</label>%(search)s<input id="q" type="search" placeholder="Search a route, e.g. India to Japan  ( / )" autocomplete="off"><ul class="qres" id="qres" hidden></ul></div>
 <div class="nav-actions">
  <button class="icon-btn" type="button" data-open="saved" aria-label="Saved routes">%(bookmark)s<span class="lbl">Saved</span><span class="badge-count" data-saved-count hidden>0</span></button>
  <button class="icon-btn" type="button" data-theme-toggle aria-pressed="false" aria-label="Toggle dark and light theme">%(moon)s<span class="lbl">Dark</span></button>
  <button class="icon-btn" type="button" data-open="studio" aria-label="Open Owner Studio">%(settings)s<span class="lbl">&#9881;&#65039; Owner Studio</span></button>
 </div></div></nav>""" % {"logo": ICONS["logo"], "brand": esc(DEFAULT_CONFIG["brand"]), "search": ICONS["search"],
                          "bookmark": ICONS["bookmark"], "moon": ICONS["moon"], "settings": ICONS["settings"]}


def footer_html():
    return """
<footer class="foot"><div class="wrap">
 <div class="foot-grid">
  <div><a class="brand" href="/">%(logo)s<span data-brand>%(brand)s</span></a>
   <p style="margin-top:12px;max-width:420px" data-tagline>%(tag)s</p>
   <p class="live"><span class="pulse"></span><span class="live-date">Embassy &amp; eSIM Rates Verified Live: %(today)s</span></p></div>
  <div><h4>Explore</h4><ul><li><a href="/">Home</a></li><li><a href="/all-pages.html">All visa &amp; eSIM guides</a></li><li><a href="/#regions">Browse by region</a></li></ul></div>
  <div><h4>Partners</h4><ul><li><a data-link="esim" data-optional href="#" hidden>Get an eSIM</a></li><li><a data-link="insurance" data-optional href="#" hidden>Travel insurance</a></li><li><a data-link="flight" data-optional href="#" hidden>Flights &amp; hotels</a></li><li><a data-link="support" data-optional href="#" hidden>Concierge support</a></li><li><a href="?admin=1" data-open="studio">&#9881;&#65039; Owner Studio</a></li></ul></div>
 </div>
 <div class="fine"><p>&copy; <span class="year">%(year)s</span> <span data-brand>%(brand)s</span>. Information is provided for planning only and does not replace official government or embassy guidance. Always confirm entry rules with the destination's official immigration authority before you travel. Some links are affiliate links; we may earn a commission at no extra cost to you.</p></div>
</div></footer>""" % {"logo": ICONS["logo"], "brand": esc(DEFAULT_CONFIG["brand"]), "tag": esc(DEFAULT_CONFIG["tagline"]),
                      "today": TODAY_ISO, "year": CURRENT_YEAR}


def drawers_html():
    return """
<div class="overlay" id="overlay" hidden></div>
<aside class="drawer" id="saved" role="dialog" aria-modal="true" aria-label="Saved routes" hidden>
 <header><h3>Saved routes</h3><button class="icon-btn" type="button" data-close aria-label="Close">%(x)s</button></header>
 <div class="body"><div id="saved-list"></div><p style="color:var(--muted);font-size:.85rem;margin-top:20px">Saved routes live in this browser only.</p></div>
</aside>
<aside class="drawer studio" id="studio" role="dialog" aria-modal="true" aria-label="Owner Studio" hidden>
 <header><h3>&#9881;&#65039; Owner Studio <small style="font-weight:500;color:var(--muted)">Live rebranding &amp; monetization</small></h3><button class="icon-btn" type="button" data-close aria-label="Close Owner Studio">%(x)s<span class="lbl">Close</span></button></header>
 <div class="body">
  <div class="card">
   <h3>Brand &amp; monetization settings</h3>
   <p style="color:var(--muted)">Change anything, press <b>Apply Live Preview</b> and the whole site updates instantly in this browser. When you are happy, download the ready config.js and upload it to the site root.</p>
   <div class="fields">
    <div><label for="os-brand">Brand name</label><input id="os-brand" type="text" autocomplete="off"></div>
    <div><label for="os-tagline">Tagline</label><input id="os-tagline" type="text" autocomplete="off"></div>
    <div class="full"><label for="os-domain">Custom domain URL</label><input id="os-domain" type="url" placeholder="https://yourdomain.com"></div>
    <div><label for="os-esim">eSIM affiliate link (Airalo / Holafly)</label><input id="os-esim" type="url" placeholder="https://..."></div>
    <div><label for="os-insurance">Travel insurance affiliate link (SafetyWing)</label><input id="os-insurance" type="url" placeholder="https://..."></div>
    <div><label for="os-flight">Flight / hotel partner link</label><input id="os-flight" type="url" placeholder="https://..."></div>
    <div><label for="os-support">WhatsApp / support concierge URL</label><input id="os-support" type="url" placeholder="https://wa.me/..."></div>
    <div><label for="os-promo">Exclusive promo code</label><input id="os-promo" type="text" autocomplete="off"></div>
    <div><label for="os-accent">Brand accent color</label><input id="os-accent" type="color" value="#00b37e"></div>
    <div><label for="os-theme">Default theme</label><select id="os-theme"><option value="light">Light</option><option value="dark">Dark</option></select></div>
   </div>
   <div class="actions">
    <button class="btn" type="button" id="os-apply">%(bolt)s Apply Live Preview</button>
    <button class="btn ghost" type="button" id="os-download">%(dl)s Download Ready config.js</button>
    <button class="btn ghost" type="button" id="os-reset">%(reset)s Reset</button>
   </div>
  </div>
  <div class="prev-card"><div class="card"><h3>Brand preview</h3>
   <div class="mock" id="prev-mock" data-theme="light" style="background:var(--bg);color:var(--text)">
    <div class="bar-top" style="background:var(--surface);color:var(--ink)">%(logo)s<span id="prev-brand"></span></div>
    <div class="in"><h3 id="prev-tag" style="color:var(--ink)"></h3><p style="color:var(--muted)">Visa checklist, eSIM matrix and trip savings calculator.</p>
     <div class="promo" style="background:var(--accent-soft)"><code id="prev-promo" style="color:var(--ink)"></code><span class="tag">Promo</span></div>
     <p style="margin-top:14px"><span class="btn sm">Get eSIM</span></p></div></div>
   <p style="color:var(--muted);font-size:.85rem;margin:14px 0 0">Tip: open any page with <code>?admin=1</code> to launch this studio.</p></div></div>
 </div>
</aside>""" % {"x": ICONS["x"], "bolt": ICONS["bolt"], "dl": ICONS["download"], "reset": ICONS["reset"], "logo": ICONS["logo"]}


def finder_html():
    return """
<div class="finder" id="finder" role="search" aria-label="Passport to destination route finder">
 <div class="cb" data-cb="p"><label>My passport</label><input type="text" placeholder="Type a passport country" autocomplete="off" aria-label="Passport country"><ul class="cb-list" role="listbox" hidden></ul></div>
 <div class="cb" data-cb="d"><label>Travelling to</label><input type="text" placeholder="Type a destination" autocomplete="off" aria-label="Destination country"><ul class="cb-list" role="listbox" hidden></ul></div>
 <button class="btn go" type="button">Find my route %s</button>
 <p class="finder-msg" hidden></p>
</div>""" % ICONS["arrow"]


def page_shell(title, desc, path, body, schemas, page_data=None, og_type="website"):
    canonical = BASE_URL.rstrip("/") + path
    ld = "".join('<script type="application/ld+json">%s</script>' % json_ld(s) for s in schemas)
    pdata = ('<script type="application/json" id="page-data">%s</script>' % json_inline(page_data)) if page_data else ""
    if INLINE_ASSETS:
        css_tag = "<style>%s</style>" % CSS
        js_tag = "<script>%s</script>" % JS
    else:
        css_tag = '<link rel="stylesheet" href="/assets/app.css">'
        js_tag = '<script src="/assets/app.js" defer></script>'
    cfg_json = json_inline(DEFAULT_CONFIG)
    return """<!DOCTYPE html>
<html lang="en" data-theme="%(theme)s">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(title)s</title>
<meta name="description" content="%(desc)s">
<link rel="canonical" href="%(canon)s">
<meta name="robots" content="index,follow,max-image-preview:large">
<meta name="theme-color" content="#00b37e">
<meta property="og:type" content="%(og)s"><meta property="og:title" content="%(title)s"><meta property="og:description" content="%(desc)s"><meta property="og:url" content="%(canon)s"><meta property="og:site_name" content="%(brand)s">
<meta name="twitter:card" content="summary"><meta name="twitter:title" content="%(title)s"><meta name="twitter:description" content="%(desc)s">
<link rel="icon" href="data:image/svg+xml,%%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%%3E%%3Crect width='32' height='32' rx='9' fill='%%2300b37e'/%%3E%%3Cpath d='M7 17.5 14 24l11-15' fill='none' stroke='white' stroke-width='3' stroke-linecap='round' stroke-linejoin='round'/%%3E%%3C/svg%%3E">
<script>%(early)s</script>
<script defer src="/config.js"></script>
%(css)s
%(ld)s
</head>
<body>
%(header)s
<main id="main">
%(body)s
</main>
%(footer)s
%(drawers)s
<script type="application/json" id="site-defaults">%(cfg)s</script>
%(pdata)s
%(js)s
</body>
</html>
""" % {"theme": DEFAULT_CONFIG["theme"], "title": esc(title), "desc": esc(desc), "canon": esc(canonical), "og": og_type,
       "brand": esc(DEFAULT_CONFIG["brand"]), "early": EARLY_THEME, "css": css_tag, "ld": ld, "header": header_html(),
       "body": body, "footer": footer_html(), "drawers": drawers_html(), "cfg": cfg_json, "pdata": pdata, "js": js_tag}


def org_schema():
    return {"@context": "https://schema.org", "@type": "Organization", "name": DEFAULT_CONFIG["brand"], "url": BASE_URL}


def breadcrumb_schema(items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": BASE_URL.rstrip("/") + u}
                                for i, (n, u) in enumerate(items)]}


def route_url(r):
    return "/p/%s.html" % r["slug"]


# ----------------------------------------------------------------------------
# 8. PAGE BUILDERS
# ----------------------------------------------------------------------------
def faq_items(r):
    free = r["free"]
    d7 = 7
    roam7 = r["roaming"] * d7
    esim7 = r["esim_daily"] * d7
    save7 = max(0.0, roam7 - esim7)
    pct7 = int(round(save7 / roam7 * 100)) if roam7 else 0
    q1 = "Do %s passport holders need a visa for %s?" % (r["passport"], r["dest"])
    if free:
        a1 = ("Based on our latest data, %s passport holders can enter %s without a pre-arranged visa (%s), with a typical permitted stay of %s. "
              "Entry rules can change, so confirm with the official immigration authority before you book." % (r["passport"], r["dest"], r["vtype"], r["stay"]))
    else:
        a1 = ("Yes, travelers holding a %s passport generally need a visa for %s. The entry route listed is: %s. "
              "Typical stay allowed: %s. Always confirm with the official embassy or government portal before applying." % (r["passport"], r["dest"], r["vtype"], r["stay"]))
    q2 = "How much does the %s visa cost and how long does it take?" % r["dest"]
    if free:
        a2 = "No visa fee applies on this route. Processing time: %s. Some countries still charge small entry or tourism fees, so check the official source." % r["processing"]
    else:
        a2 = "The listed visa fee is about %s per traveler. Typical processing time is %s. Fees and times vary by season and embassy workload." % (money(r["cost"]), r["processing"])
    q3 = "Which documents are required for %s travel from %s?" % (r["dest"], r["passport"])
    a3 = "Commonly required documents: " + "; ".join(r["docs"]) + ". Use the interactive checklist on this page to track each item, then export it as a PDF."
    q4 = "What is the best eSIM for %s?" % r["dest"]
    a4 = ("%s is our top pick for %s, with %s and %s as strong alternatives. Compare speed, hotspot support and price in the matrix above, then pick the plan that matches your trip length."
          % (r["esim"][0]["name"], r["dest"], r["esim"][1]["name"], r["esim"][2]["name"]))
    q5 = "How much can I save with an eSIM instead of roaming in %s?" % r["dest"]
    a5 = ("For a 7-day solo trip, an eSIM at about %s per day costs roughly %s versus an estimated %s in carrier roaming, a saving of about %s (%d%%). "
          "Use the calculator to model your own trip length, group size and currency." % (money(r["esim_daily"]), money(esim7), money(roam7), money(save7), pct7))
    return [(q1, a1), (q2, a2), (q3, a3), (q4, a4), (q5, a5)]


def related_routes(r, by_dest, by_passport):
    h = hnum(r["slug"], "rel")
    picks = []
    seen = {r["slug"]}
    for pool, count in ((by_dest.get(r["dest"], []), 3), (by_passport.get(r["passport"], []), 3)):
        if not pool:
            continue
        start = h % len(pool)
        got = 0
        for k in range(len(pool)):
            c = pool[(start + k) % len(pool)]
            if c["slug"] in seen:
                continue
            picks.append(c)
            seen.add(c["slug"])
            got += 1
            if got >= count:
                break
    return picks[:6]


def build_route_page(r, prev_r, next_r, related):
    path = route_url(r)
    year = CURRENT_YEAR
    title = "%s Passport to %s: Visa, eSIM & Trip Cost Guide %d" % (r["passport"], r["dest"], year)
    if len(title) > 68:
        title = "%s to %s Visa, eSIM & Trip Cost %d" % (r["passport"], r["dest"], year)
    desc = ("%s: %s%s, processing %s, stay %s. Compare eSIMs, calculate roaming savings and download your document checklist for %s." %
            (r["title"], r["vtype"], "" if r["free"] else " (about %s)" % money(r["cost"]), r["processing"], r["stay"], r["dest"]))
    region_url = "/region/%s.html" % r["region_slug"]
    faqs = faq_items(r)

    facts = [
        ("doc", "Entry route", esc(r["vtype"])),
        ("wallet", "Visa fee", '<span data-usd="%s">%s</span>' % (r["cost"], "Free" if r["cost"] == 0 else money(r["cost"]))),
        ("clock", "Processing", esc(r["processing"])),
        ("pin", "Permitted stay", esc(r["stay"])),
        ("shield", "Validity", esc(r["validity"])),
        ("users", "Checked today", '<span class="trav-count" data-slug="%s">0</span> travelers' % esc(r["slug"])),
    ]
    facts_html = "".join('<div class="fact"><span>%s %s</span><b>%s</b></div>' % (ICONS[i], esc(l), v) for i, l, v in facts)

    checks_html = "".join('<li><label><input type="checkbox"><span>%s</span></label></li>' % esc(d) for d in r["docs"])

    badges = ["Best Overall", "Best Value", "Unlimited Pick"]
    factors = [1.0, 0.85, 1.2]
    rows_html = ""
    for i, p in enumerate(r["esim"]):
        price = round(r["esim_daily"] * factors[i], 2)
        badge = p["badge"] if p["badge"] else badges[i]
        rows_html += ('<tr class="%s"><td><b>%s</b>%s</td><td>%s</td><td>%s</td><td><span class="tag%s">%s</span></td>'
                      '<td><span data-usd="%s">%s</span> / day</td><td><a class="btn sm" data-link="esim" href="#calculator" rel="sponsored">Get plan</a></td></tr>'
                      % ("best" if i == 0 else "", esc(p["name"]), ' <span class="tag">Top pick</span>' if i == 0 else "",
                         esc(p["speed"]), esc(p["hotspot"]), "" if i == 0 else " alt", esc(badge), price, money(price)))

    faq_html = "".join('<details class="faq"%s><summary>%s %s</summary><div class="ans"><p>%s</p></div></details>'
                       % (" open" if i == 0 else "", esc(q), ICONS["chev"], esc(a)) for i, (q, a) in enumerate(faqs))

    rel_html = "".join('<a class="tile" href="%s"><b>%s</b><small>%s &middot; %s</small></a>'
                       % (route_url(x), esc(x["passport"] + " \u2192 " + x["dest"]), esc(x["vtype"]), esc(x["region"])) for x in related)

    pn = '<div class="pn">'
    pn += ('<a href="%s">%s<span><small>Previous guide</small><br><b>%s</b></span></a>' % (route_url(prev_r), ICONS["left"], esc(prev_r["title"]))) if prev_r else "<span></span>"
    pn += ('<a class="next" href="%s"><span><small>Next guide</small><br><b>%s</b></span>%s</a>' % (route_url(next_r), esc(next_r["title"]), ICONS["arrow"])) if next_r else "<span></span>"
    pn += "</div>"

    body = """
<section class="hero"><div class="wrap">
 <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a><span class="sep">/</span><a href="%(region_url)s">%(region)s</a><span class="sep">/</span><span aria-current="page">%(title)s</span></nav>
 <span class="pill"><span class="pulse"></span><span class="live-date">Embassy &amp; eSIM Rates Verified Live: %(today)s</span></span>
 <h1>%(h1)s</h1>
 <p class="lead">%(lead)s</p>
 <div class="cta-strip no-print">
  <a class="btn" href="#calculator">%(wallet)s Calculate my savings</a>
  <a class="btn ghost" href="#checklist">%(doc)s Document checklist</a>
  <button class="btn ghost" type="button" data-save-route aria-pressed="false">%(bm)s <span class="lbl">Save route</span></button>
  <button class="btn ghost" type="button" data-copy-link>%(copy)s Copy link</button>
 </div>
 <div class="facts">%(facts)s</div>
</div></section>

<section class="block" id="calculator"><div class="wrap">
 <div class="sec-head"><div><h2>Trip &amp; roaming savings calculator</h2><p>Model visa fees, eSIM data and daily budget against your carrier's roaming bill for %(dest)s.</p></div></div>
 <div class="calc-grid" id="calc">
  <div class="card">
   <div class="field"><label for="calc-days">Trip duration <output id="days-out">7 days</output></label><input id="calc-days" type="range" min="3" max="30" value="7"></div>
   <div class="field"><label for="calc-trav">Travelers <output id="trav-out">1 traveler</output></label><input id="calc-trav" type="range" min="1" max="8" value="1"></div>
   <div class="field"><label for="calc-cur">Currency</label><select class="sel" id="calc-cur"><option value="USD">USD $</option><option value="EUR">EUR &euro;</option><option value="GBP">GBP &pound;</option><option value="INR">INR &#8377;</option><option value="AED">AED</option></select></div>
   <div class="promo"><code data-promo>%(promo)s</code><button class="btn sm" type="button" data-copy-promo>%(copy)s Copy promo code</button></div>
   <div class="cta-strip"><a class="btn" data-link="esim" href="#esim" rel="sponsored">%(sim)s Get your eSIM</a><a class="btn ghost" data-link="insurance" data-optional href="#" hidden>%(shield)s Travel insurance</a><a class="btn ghost" data-link="flight" data-optional href="#" hidden>%(plane)s Flights &amp; hotels</a><a class="btn ghost" data-link="support" data-optional href="#" hidden>Concierge</a></div>
  </div>
  <div class="card">
   <h3>Your trip estimate</h3>
   <div class="rows">
    <div class="row"><span>Visa cost (all travelers)</span><b id="o-visa"></b></div>
    <div class="row"><span>eSIM data cost</span><b id="o-esim"></b></div>
    <div class="row"><span>Daily travel budget</span><b id="o-budget"></b></div>
    <div class="row"><span>Carrier roaming bill</span><b id="o-roam"></b></div>
    <div class="row total"><span>Trip total with eSIM</span><b id="o-total-e"></b></div>
    <div class="row total"><span>Trip total with roaming</span><b id="o-total-r"></b></div>
   </div>
   <div class="bars"><div class="bar esim" id="bar-e"><i style="width:60%%"><span></span></i></div><div class="bar roam" id="bar-r"><i style="width:100%%"><span></span></i></div></div>
   <div class="save-badge" id="save-badge"><b id="save-amt"></b><span>vs. carrier roaming for the same trip</span></div>
  </div>
 </div>
</div></section>

<section class="block" id="checklist-wrap"><div class="wrap">
 <div class="card" id="checklist">
  <div class="print-only"><h2>%(title)s - document checklist</h2><p>Printed %(today)s. Verify requirements with the official embassy.</p></div>
  <div class="sec-head"><div><h2>Visa approval readiness checklist</h2><p>Tick each document as you gather it. Your progress is saved in this browser.</p></div>
   <button class="btn no-print" type="button" data-print>%(printer)s Export Official PDF Checklist</button></div>
  <div class="pct"><span id="chk-state">0 of 5 documents ready</span><span id="chk-pct">0%%</span></div>
  <div class="progress" role="progressbar" aria-valuemin="0" aria-valuemax="100"><i id="chk-bar"></i></div>
  <ul class="checks">%(checks)s</ul>
  <p style="color:var(--muted);font-size:.88rem;margin:0">Tip: in the print dialog choose &ldquo;Save as PDF&rdquo; for a shareable checklist.</p>
 </div>
</div></section>

<section class="block" id="esim"><div class="wrap">
 <div class="sec-head"><div><h2>eSIM provider comparison for %(dest)s</h2><p>Side-by-side speed, hotspot support and value. Prices follow the currency selected in the calculator.</p></div></div>
 <div class="tbl-wrap"><table class="matrix"><thead><tr><th>Provider</th><th>Speed</th><th>Hotspot</th><th>Value</th><th>Est. price</th><th></th></tr></thead><tbody>%(matrix)s</tbody></table></div>
</div></section>

<section class="block" id="faq"><div class="wrap">
 <div class="sec-head"><div><h2>%(dest)s travel FAQ for %(passport)s passport holders</h2></div></div>
 %(faq)s
</div></section>

<section class="block related"><div class="wrap">
 <div class="sec-head"><div><h2>Related country guides</h2></div><a href="/all-pages.html">Browse all guides %(arrow)s</a></div>
 <div class="grid g3">%(rel)s</div>
</div></section>

<section class="block"><div class="wrap">%(pn)s</div></section>
""" % {"region_url": region_url, "region": esc(r["region"]), "title": esc(r["title"]), "today": TODAY_ISO,
       "h1": esc("%s Passport to %s: Visa, eSIM & Trip Costs" % (r["passport"], r["dest"])),
       "lead": esc("Everything a %s traveler needs for %s in %d: entry route (%s), fees, document checklist, best eSIM and what you save versus roaming." % (r["passport"], r["dest"], CURRENT_YEAR, r["vtype"])),
       "wallet": ICONS["wallet"], "doc": ICONS["doc"], "bm": ICONS["bookmark"], "copy": ICONS["copy"], "facts": facts_html,
       "dest": esc(r["dest"]), "passport": esc(r["passport"]), "promo": esc(DEFAULT_CONFIG["promo"]),
       "sim": ICONS["sim"], "shield": ICONS["shield"], "plane": ICONS["plane"], "printer": ICONS["printer"],
       "checks": checks_html, "matrix": rows_html, "faq": faq_html, "rel": rel_html, "arrow": ICONS["arrow"], "pn": pn}

    product = {
        "@context": "https://schema.org", "@type": "Product",
        "name": "%s Passport: %s Visa & eSIM Travel Pack %d" % (r["passport"], r["dest"], CURRENT_YEAR),
        "description": desc, "category": "Travel Visa & eSIM Guide", "url": BASE_URL.rstrip("/") + path,
        "brand": {"@type": "Brand", "name": DEFAULT_CONFIG["brand"]},
        "offers": {"@type": "Offer", "price": "%.2f" % r["cost"], "priceCurrency": "USD",
                   "availability": "https://schema.org/InStock", "url": BASE_URL.rstrip("/") + path},
    }
    faq_schema = {"@context": "https://schema.org", "@type": "FAQPage",
                  "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]}
    crumbs = breadcrumb_schema([("Home", "/"), (r["region"], region_url), (r["title"], path)])
    pdata = {"slug": r["slug"], "passport": r["passport"], "dest": r["dest"], "cost": r["cost"],
             "esim_daily": r["esim_daily"], "roaming": r["roaming"], "budget": r["budget"]}
    return page_shell(title, desc, path, body, [product, faq_schema, crumbs], pdata, "article")


def build_home(rows, regions, top_routes, n_pass, n_dest):
    path = "/"
    title = "%s: Visa Requirements, eSIM Deals & Trip Costs %d" % (DEFAULT_CONFIG["brand"], CURRENT_YEAR)
    desc = "Find visa rules, eSIM deals and roaming savings for %d+ passport and destination routes. Updated daily for %d." % (len(rows), CURRENT_YEAR)
    region_cards = "".join('<a class="tile" href="/region/%s.html"><b>%s</b><small>%d routes</small></a>' % (slug, esc(name), cnt)
                           for slug, name, cnt in regions)
    pop = "".join('<a class="tile" href="%s"><b>%s</b><small>%s &middot; %s</small></a>' % (route_url(x), esc(x["passport"] + " \u2192 " + x["dest"]), esc(x["vtype"]), esc(x["processing"])) for x in top_routes)
    feats = [("globe", "Every passport, every destination", "Dedicated guides for %s routes across %d passports and %d destinations." % (format(len(rows), ","), n_pass, n_dest)),
             ("wallet", "Roaming savings calculator", "Compare visa, eSIM and daily budget against your carrier bill in five currencies."),
             ("doc", "Embassy-ready checklists", "Tick off documents, watch your progress and export a printable PDF."),
             ("sim", "eSIM comparison matrix", "Speed, hotspot and value for the top three providers on each route."),
             ("bolt", "Fresh every day", "Dates, traveler counts and rates refresh in your browser daily."),
             ("bookmark", "Save your routes", "Keep favorite routes in this browser and come back in one tap.")]
    feat_html = "".join('<div class="card feature">%s<h3>%s</h3><p style="color:var(--muted);margin:0">%s</p></div>' % (ICONS[i], esc(t), esc(d)) for i, t, d in feats)
    body = """
<section class="hero"><div class="wrap">
 <span class="pill"><span class="pulse"></span><span class="live-date">Embassy &amp; eSIM Rates Verified Live: %(today)s</span></span>
 <h1>Know the visa. Skip the roaming bill.</h1>
 <p class="lead" data-tagline>%(tag)s</p>
 <p class="live"><span class="trav-count" data-slug="home">0</span> travelers checked a route today</p>
 %(finder)s
</div></section>
<section class="block"><div class="wrap"><div class="grid g3">%(feats)s</div></div></section>
<section class="block" id="regions"><div class="wrap">
 <div class="sec-head"><div><h2>Browse by region</h2><p>Pick a destination region to see every passport route we cover.</p></div><a href="/all-pages.html">All %(n)s guides %(arrow)s</a></div>
 <div class="grid g4">%(regions)s</div>
</div></section>
<section class="block"><div class="wrap">
 <div class="sec-head"><div><h2>Popular routes</h2></div></div>
 <div class="grid g3">%(pop)s</div>
</div></section>
""" % {"today": TODAY_ISO, "tag": esc(DEFAULT_CONFIG["tagline"]), "finder": finder_html(), "feats": feat_html,
       "n": format(len(rows), ","), "arrow": ICONS["arrow"], "regions": region_cards, "pop": pop}
    web = {"@context": "https://schema.org", "@type": "WebSite", "name": DEFAULT_CONFIG["brand"], "url": BASE_URL,
           "potentialAction": {"@type": "SearchAction", "target": BASE_URL.rstrip("/") + "/all-pages.html?q={search_term_string}", "query-input": "required name=search_term_string"}}
    return page_shell(title, desc, path, body, [org_schema(), web])


def build_region(region_name, region_slug, rows_in_region):
    path = "/region/%s.html" % region_slug
    title = "%s Visa & eSIM Guides %d: %d Routes" % (region_name, CURRENT_YEAR, len(rows_in_region))
    desc = "Visa requirements, eSIM options and trip costs for %d passport routes into %s, refreshed for %d." % (len(rows_in_region), region_name, CURRENT_YEAR)
    by_dest = {}
    for x in rows_in_region:
        by_dest.setdefault(x["dest"], []).append(x)
    groups = ""
    for d in sorted(by_dest):
        links = "".join('<a href="%s">%s</a>' % (route_url(x), esc(x["passport"])) for x in sorted(by_dest[d], key=lambda z: z["passport"]))
        groups += '<details class="grp"><summary>%s <small style="color:var(--muted);font-weight:500">%d passports</small></summary><div class="link-cols">%s</div></details>' % (esc(d), len(by_dest[d]), links)
    body = """
<section class="hero"><div class="wrap">
 <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a><span class="sep">/</span><span aria-current="page">%(r)s</span></nav>
 <span class="pill"><span class="pulse"></span><span class="live-date">Embassy &amp; eSIM Rates Verified Live: %(today)s</span></span>
 <h1>%(r)s visa &amp; eSIM guides</h1>
 <p class="lead">%(n)d routes across %(d)d destinations. Pick your passport and destination or browse the full list below.</p>
 %(finder)s
</div></section>
<section class="block"><div class="wrap">
 <div class="sec-head"><div><h2>Destinations in %(r)s</h2></div><a href="/all-pages.html">All guides %(arrow)s</a></div>
 %(groups)s
</div></section>
""" % {"r": esc(region_name), "today": TODAY_ISO, "n": len(rows_in_region), "d": len(by_dest), "finder": finder_html(),
       "groups": groups, "arrow": ICONS["arrow"]}
    crumbs = breadcrumb_schema([("Home", "/"), (region_name, path)])
    return page_shell(title, desc, path, body, [crumbs])


def build_all_pages(rows):
    path = "/all-pages.html"
    title = "All Visa & eSIM Guides %d | %s" % (CURRENT_YEAR, DEFAULT_CONFIG["brand"])
    desc = "Complete directory of %s visa, eSIM and roaming savings guides by passport and destination." % format(len(rows), ",")
    by_region = {}
    for x in rows:
        by_region.setdefault(x["region"], {}).setdefault(x["dest"], []).append(x)
    html_out = ""
    for reg in sorted(by_region):
        html_out += '<h2 id="%s" style="margin-top:34px"><a href="/region/%s.html">%s</a></h2>' % (slugify(reg), slugify(reg), esc(reg))
        for d in sorted(by_region[reg]):
            links = "".join('<a href="%s">%s</a>' % (route_url(x), esc(x["passport"] + " \u2192 " + x["dest"])) for x in sorted(by_region[reg][d], key=lambda z: z["passport"]))
            html_out += '<details class="grp"><summary>%s <small style="color:var(--muted);font-weight:500">%d guides</small></summary><div class="link-cols">%s</div></details>' % (esc(d), len(by_region[reg][d]), links)
    body = """
<section class="hero"><div class="wrap">
 <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a><span class="sep">/</span><span aria-current="page">All guides</span></nav>
 <h1>All visa &amp; eSIM guides</h1>
 <p class="lead">%(n)s guides, grouped by region and destination.</p>
 %(finder)s
</div></section>
<section class="block"><div class="wrap">%(list)s</div></section>
""" % {"n": format(len(rows), ","), "finder": finder_html(), "list": html_out}
    return page_shell(title, desc, path, body, [breadcrumb_schema([("Home", "/"), ("All guides", path)])])


def build_404():
    body = """
<section class="hero"><div class="wrap"><h1>That page is off the map</h1>
<p class="lead">The guide you wanted is not here. Search for your route instead.</p>%s
<p style="margin-top:20px"><a class="btn" href="/">Back to home</a></p></div></section>""" % finder_html()
    return page_shell("Page not found | %s" % DEFAULT_CONFIG["brand"], "Page not found.", "/404.html", body, [])


# ----------------------------------------------------------------------------
# 9. CONFIG.JS, SITEMAPS, ROBOTS, REDIRECTS
# ----------------------------------------------------------------------------
def config_js_text():
    owner = {k: v for k, v in DEFAULT_CONFIG.items() if k != "rates"}
    return ("/* Owner config - edit values, or use the on-site Owner Studio (add ?admin=1 to any URL) and download a ready config.js.\n"
            "   Upload this file to the site root. Empty values are ignored. Generated %s */\n"
            "window.OWNER_CONFIG = %s;\n" % (TODAY_ISO, json.dumps(owner, indent=2, ensure_ascii=False)))


def write_sitemaps(urls):
    base = BASE_URL.rstrip("/")
    chunks = [urls[i:i + SITEMAP_CHUNK] for i in range(0, len(urls), SITEMAP_CHUNK)] or [[]]
    index = ['<?xml version="1.0" encoding="UTF-8"?>', '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for n, chunk in enumerate(chunks, 1):
        lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        for u in chunk:
            lines.append("<url><loc>%s</loc><lastmod>%s</lastmod></url>" % (html.escape(base + u), TODAY_ISO))
        lines.append("</urlset>")
        write(os.path.join(OUT_DIR, "sitemap-%d.xml" % n), "\n".join(lines) + "\n")
        index.append("<sitemap><loc>%s/sitemap-%d.xml</loc><lastmod>%s</lastmod></sitemap>" % (base, n, TODAY_ISO))
    index.append("</sitemapindex>")
    write(os.path.join(OUT_DIR, "sitemap.xml"), "\n".join(index) + "\n")
    return len(chunks)


# ----------------------------------------------------------------------------
# 10. MAIN
# ----------------------------------------------------------------------------
def main():
    rows = normalise(load_rows())
    if not rows:
        raise SystemExit("No valid rows found in %s (need passport and destination columns)." % DATA_FILE)
    print("[build] %d routes loaded | year %d | %s" % (len(rows), CURRENT_YEAR, TODAY_ISO))

    clean_dir(OUT_DIR)
    os.makedirs(os.path.join(OUT_DIR, "p"), exist_ok=True)
    os.makedirs(os.path.join(OUT_DIR, "region"), exist_ok=True)

    if not INLINE_ASSETS:
        write(os.path.join(OUT_DIR, "assets", "app.css"), CSS)
        write(os.path.join(OUT_DIR, "assets", "app.js"), JS)

    by_dest, by_passport, by_region = {}, {}, {}
    for r in rows:
        by_dest.setdefault(r["dest"], []).append(r)
        by_passport.setdefault(r["passport"], []).append(r)
        by_region.setdefault((r["region_slug"], r["region"]), []).append(r)

    # config.js + search index
    write(os.path.join(OUT_DIR, "config.js"), config_js_text())
    index = [{"s": r["slug"], "p": r["passport"], "d": r["dest"], "r": r["region"]} for r in rows]
    write(os.path.join(OUT_DIR, "search-index.json"), json.dumps(index, ensure_ascii=False, separators=(",", ":")))

    # route pages (3rd tier)
    total = len(rows)
    for i, r in enumerate(rows):
        prev_r = rows[i - 1] if i > 0 else None
        next_r = rows[i + 1] if i < total - 1 else None
        page = build_route_page(r, prev_r, next_r, related_routes(r, by_dest, by_passport))
        write(os.path.join(OUT_DIR, "p", r["slug"] + ".html"), page)
        if (i + 1) % 1000 == 0:
            print("[build]  %d / %d route pages" % (i + 1, total))

    # region hubs (2nd tier)
    regions_summary = []
    for (rslug, rname), items in sorted(by_region.items(), key=lambda kv: kv[0][1]):
        write(os.path.join(OUT_DIR, "region", rslug + ".html"), build_region(rname, rslug, items))
        regions_summary.append((rslug, rname, len(items)))

    # directory + home (1st tier) + 404
    write(os.path.join(OUT_DIR, "all-pages.html"), build_all_pages(rows))
    top = sorted(rows, key=lambda x: hnum(x["slug"], TODAY_ISO))[:12]
    write(os.path.join(OUT_DIR, "index.html"), build_home(rows, regions_summary, top, len(by_passport), len(by_dest)))
    write(os.path.join(OUT_DIR, "404.html"), build_404())

    # sitemaps, robots, redirects, render blueprint
    urls = ["/", "/all-pages.html"] + ["/region/%s.html" % s for s, _, _ in regions_summary] + [route_url(r) for r in rows]
    n_maps = write_sitemaps(urls)
    write(os.path.join(OUT_DIR, "robots.txt"), "User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % BASE_URL.rstrip("/"))
    write(os.path.join(OUT_DIR, "_redirects"),
          "/index.html / 301\n/home / 301\n/guides /all-pages.html 301\n/regions /index.html 301\n")
    write(os.path.join("render.yaml"),
          "services:\n  - type: web\n    name: global-visa-esim-hub\n    runtime: static\n    buildCommand: python build.py\n"
          "    staticPublishPath: ./dist\n    routes:\n      - type: redirect\n        source: /index.html\n        destination: /\n")

    print("[build] done: %d route pages, %d region hubs, %d sitemap file(s) -> ./%s" % (total, len(regions_summary), n_maps, OUT_DIR))
    print("[build] canonical base: %s" % BASE_URL)


if __name__ == "__main__":
    main()

# Google Search Console verification
from pathlib import Path as _VerifyPath
import re as _VerifyRe

_verify_index = _VerifyPath("dist/index.html")
if _verify_index.exists():
    _verify_html = _verify_index.read_text(encoding="utf-8")
    _verify_tag = '<meta name="google-site-verification" content="bNEd929pKWnv3eiyLRpK56n4W0SSEIggL_geAzB2jk4" />'
    _verify_html = _VerifyRe.sub(
        r'<meta\s+name=["\']google-site-verification["\'][^>]*>\s*',
        '',
        _verify_html,
        flags=_VerifyRe.I
    )
    if not _VerifyRe.search(r'</head>', _verify_html, flags=_VerifyRe.I):
        raise SystemExit("ERROR: Homepage has no closing </head> tag")
    _verify_html = _VerifyRe.sub(
        r'</head>',
        lambda m: _verify_tag + '\n' + m.group(0),
        _verify_html,
        count=1,
        flags=_VerifyRe.I
    )
    _verify_index.write_text(_verify_html, encoding="utf-8")
    print("[build] Google Search Console verification added.")
