#!/usr/bin/env python3
"""Generate static Atom feeds from sitemap.xml + local article HTML."""
from __future__ import annotations

import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://audioforge-2b2.pages.dev"
MAX = 50


def meta(blob: str, pattern: str) -> str:
    m = re.search(pattern, blob, re.I | re.S)
    return html.unescape(m.group(1)).strip() if m else ""


def rfc3339(value: str) -> str:
    if not value:
        return datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    try:
        return datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=timezone.utc).isoformat()
    except ValueError:
        return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def collect() -> list[dict]:
    urls = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", (ROOT / "sitemap.xml").read_text(encoding="utf-8"))
    out = []
    for url in urls:
        path = url.split("pages.dev")[-1]
        m = re.fullmatch(r"/blog/(?:(en)/)?(\d{2})/?", path)
        if not m:
            continue
        lang = "en" if m.group(1) else "zh"
        num = m.group(2)
        f = ROOT / "blog" / ("en" if lang == "en" else "") / f"{num}.html"
        if not f.exists():
            raise SystemExit(f"no local file for {url}")
        blob = f.read_text(encoding="utf-8")
        title = meta(blob, r"<title>(.*?)</title>")
        title = re.sub(r"\s*—\s*LoudPipe\s*$", "", title)
        date = ""
        ld = re.search(r'<script\s+type="application/ld\+json">(.*?)</script>', blob, re.S)
        if ld:
            try:
                for node in json.loads(ld.group(1)).get("@graph", []):
                    if node.get("@type") == "BlogPosting":
                        date = node.get("datePublished", "")
                        break
            except Exception:
                pass
        out.append(dict(
            url=url,
            lang=lang,
            num=num,
            title=title,
            desc=meta(blob, r'<meta\s+name="description"\s+content="(.*?)"'),
            date=date,
        ))
    return out


def render(lang: str, rows: list[dict]) -> str:
    zh = lang == "zh"
    self_url = f"{BASE}/zh/feed.xml" if zh else f"{BASE}/feed.xml"
    home = f"{BASE}/" if zh else f"{BASE}/en/"
    atom_lang = "zh-Hans" if zh else "en"
    title = "LoudPipe 中文 — 音频处理与有声书指南" if zh else "LoudPipe — audio and audiobook guides"
    subtitle = (
        "响度归一、文档转有声书、配音与质检报告的实战指南。"
        if zh else
        "Hands-on guides for loudness normalization, document-to-audiobook conversion, voice-over and delivery QA."
    )
    rights = (
        "© LoudPipe。文章可引用，请注明出处并附原文链接。"
        if zh else
        "Copyright LoudPipe. Article text may be quoted with attribution and a link."
    )
    esc = lambda s: html.escape(s, quote=True)
    out = [
        '<?xml version="1.0" encoding="utf-8"?>',
        f'<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="{atom_lang}">',
        f'  <link href="{self_url}" rel="self" type="application/atom+xml" />',
        f'  <link href="{home}" rel="alternate" type="text/html" hreflang="{atom_lang}" />',
        f'  <id>{self_url}</id>',
        f'  <title type="text">{esc(title)}</title>',
        f'  <subtitle type="text">{esc(subtitle)}</subtitle>',
        f'  <updated>{rfc3339(rows[0]["date"]) if rows else rfc3339("")}</updated>',
        '  <author><name>LoudPipe</name><uri>https://audioforge-2b2.pages.dev/</uri></author>',
        f'  <rights type="text">{esc(rights)}</rights>',
    ]
    for r in rows[:MAX]:
        stamp = rfc3339(r["date"])
        out += [
            '  <entry>',
            f'    <title type="text">{esc(r["title"])}</title>',
            f'    <link href="{r["url"]}" rel="alternate" type="text/html" />',
            f'    <id>{r["url"]}</id>',
            f'    <published>{stamp}</published>',
            f'    <updated>{stamp}</updated>',
            '    <author><name>LoudPipe</name></author>',
            f'    <summary type="text">{esc(r["desc"])}</summary>',
            '  </entry>',
        ]
    out.append('</feed>')
    return "\n".join(out) + "\n"


def inject_discovery() -> None:
    targets = {
        "index.html": "zh", "en/index.html": "en",
        "blog/index.html": "zh", "blog/en/index.html": "en",
    }
    for rel, lang in targets.items():
        f = ROOT / rel
        if not f.exists():
            continue
        blob = f.read_text(encoding="utf-8")
        if 'application/atom+xml' in blob:
            continue
        url = f"{BASE}/zh/feed.xml" if lang == "zh" else f"{BASE}/feed.xml"
        tag = f'  <link rel="alternate" type="application/atom+xml" href="{url}" title="LoudPipe RSS">\n'
        if "</head>" not in blob:
            continue
        f.write_text(blob.replace("</head>", tag + "</head>", 1), encoding="utf-8")


def main() -> None:
    rows = collect()
    for lang in ("en", "zh"):
        subset = sorted((r for r in rows if r["lang"] == lang), key=lambda r: (r["date"], r["num"]), reverse=True)
        path = ROOT / ("feed.xml" if lang == "en" else "zh/feed.xml")
        path.parent.mkdir(parents=True, exist_ok=True)
        new = render(lang, subset)
        if not path.exists() or path.read_text(encoding="utf-8") != new:
            path.write_text(new, encoding="utf-8")
        print(f"{path.relative_to(ROOT)}: {len(subset)} entries")
    inject_discovery()


if __name__ == "__main__":
    main()
