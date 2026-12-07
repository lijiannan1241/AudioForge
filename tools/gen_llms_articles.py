#!/usr/bin/env python3
"""Regenerate the article index in llms.txt from sitemap.xml + local HTML."""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LLMS = ROOT / "llms.txt"
SITEMAP = ROOT / "sitemap.xml"
START = "<!-- BEGIN AUTO-GENERATED ARTICLE INDEX -->"
END = "<!-- END AUTO-GENERATED ARTICLE INDEX -->"
HEADING = "## In-depth guides (paired EN / ZH)"


def meta(blob: str, pattern: str) -> str:
    m = re.search(pattern, blob, re.I | re.S)
    return html.unescape(m.group(1)).strip() if m else ""


def collect() -> list[dict]:
    urls = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", SITEMAP.read_text(encoding="utf-8"))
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
            raise SystemExit(f"sitemap URL has no local file: {url} -> {f}")
        blob = f.read_text(encoding="utf-8")
        title = meta(blob, r"<title>(.*?)</title>")
        title = re.sub(r"\s*—\s*LoudPipe\s*$", "", title)
        desc = meta(blob, r'<meta\s+name="description"\s+content="(.*?)"')
        date = ""
        ld = re.search(r'<script\s+type="application/ld\+json">(.*?)</script>', blob, re.S)
        if ld:
            try:
                graph = json.loads(ld.group(1)).get("@graph", [])
                for node in graph:
                    if node.get("@type") == "BlogPosting":
                        date = node.get("datePublished", "")
                        break
            except Exception:
                pass
        out.append(dict(url=url, lang=lang, num=num, title=title, desc=desc, date=date))
    return out


def main() -> None:
    text = LLMS.read_text(encoding="utf-8")
    rows = collect()
    en = [r for r in rows if r["lang"] == "en"]
    zh = [r for r in rows if r["lang"] == "zh"]
    lines = [START, "", "All articles in the sitemap, ordered by publication number.", ""]
    lines.append("### English")
    lines.append("")
    for r in sorted(en, key=lambda x: x["num"]):
        tail = f" ({r['date']})" if r["date"] else ""
        lines.append(f"- {r['num']} [{r['title']}]({r['url']}) — {r['desc']}{tail}")
    lines += ["", "### 中文", ""]
    for r in sorted(zh, key=lambda x: x["num"]):
        tail = f" ({r['date']})" if r["date"] else ""
        lines.append(f"- {r['num']} [{r['title']}]({r['url']}) — {r['desc']}{tail}")
    lines += ["", END]

    if START in text and END in text:
        before, rest = text.split(START, 1)
        _, after = rest.split(END, 1)
        result = before + "\n".join(lines) + after
    else:
        m = re.search(rf"^{re.escape(HEADING)}\s*$", text, re.M)
        if not m:
            raise SystemExit(f"heading not found: {HEADING}")
        nxt = re.search(r"^## ", text[m.end():], re.M)
        end = m.end() + nxt.start() if nxt else len(text)
        result = text[:m.end()] + "\n" + "\n".join(lines) + "\n\n" + text[end:].lstrip("\n")

    LLMS.write_text(result, encoding="utf-8")
    print(f"llms.txt: {len(rows)} articles ({len(en)} EN / {len(zh)} ZH)")


if __name__ == "__main__":
    main()
