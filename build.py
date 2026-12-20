#!/usr/bin/env python3
"""Minimal editorial static blog generator for drshahinstein.github.io."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import http.server
import os
import re
import shutil
import socketserver
import unicodedata
from dataclasses import dataclass
from email.utils import format_datetime
from pathlib import Path

import markdown

# --- Site Configuration ---
SITE = {
    "title": "Taylan Öztürk",
    "meta_description": "Taylan Öztürk — Yazılar ve notlar",
    "url": "https://drshahinstein.github.io",
    "social": [
        ("GitHub", "https://github.com/DrShahinstein", "github"),
        ("Telegram", "https://t.me/DrShahinstein", "telegram"),
        ("RSS", "index.xml", "rss"),
    ],
}

ROOT_DIR = Path(__file__).resolve().parent
POSTS_DIR = ROOT_DIR / "posts"
STATIC_DIR = ROOT_DIR / "static"
OUT_DIR = ROOT_DIR / "public"

TR_MONTHS = [
    "",
    "Oca",
    "Şub",
    "Mar",
    "Nis",
    "May",
    "Haz",
    "Tem",
    "Ağu",
    "Eyl",
    "Eki",
    "Kas",
    "Ara",
]

ICONS = {
    "sun": '<svg class="icon-sun" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32 1.41 1.41M2 12h2m16 0h2M4.93 19.07l1.41-1.41m11.32-11.32 1.41-1.41"/></svg>',
    "moon": '<svg class="icon-moon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3a7 7 0 0 0 9.79 9.79z"/></svg>',
    "github": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 19c-5 1.5-5-2.5-7-3m14 6v-3.87a3.37 3.37 0 0 0-.94-2.61c3.14-.35 6.44-1.54 6.44-7A5.44 5.44 0 0 0 20 4.77 5.07 5.07 0 0 0 19.91 1S18.73.65 16 2.48a13.38 13.38 0 0 0-7 0C6.27.65 5.09 1 5.09 1A5.07 5.07 0 0 0 5 4.77a5.44 5.44 0 0 0-1.5 3.78c0 5.42 3.3 6.61 6.44 7A3.37 3.37 0 0 0 9 18.13V22"/></svg>',
    "telegram": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M15 10l-4 4l6 6l4 -16l-18 7l4 2l2 6l3 -4"/></svg>',
    "rss": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 11a9 9 0 0 1 9 9"/><path d="M4 4a16 16 0 0 1 16 16"/><circle cx="5" cy="19" r="1" fill="currentColor"/></svg>',
}


@dataclass
class Heading:
    level: int
    slug: str
    inner_html: str


@dataclass
class Post:
    slug: str
    title: str
    date: dt.date
    description: str
    draft: bool
    html_body: str
    headings: list[Heading]
    has_math: bool
    has_code: bool


def format_date_full(d: dt.date) -> str:
    return f"{d.day:02d} {TR_MONTHS[d.month]} {d.year}"


def format_date_short(d: dt.date) -> str:
    return f"{d.day:02d} {TR_MONTHS[d.month]}"


def slugify(text: str) -> str:
    tr_map = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    text = text.translate(tr_map)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return slug or "bolum"


def parse_frontmatter(raw: str) -> tuple[dict[str, str], str]:
    """Parse YAML-style (---) or TOML-style (+++) frontmatter without extra deps."""
    lines = raw.lstrip("\ufeff").splitlines()
    if not lines or lines[0].strip() not in ("---", "+++"):
        return {}, raw

    delim = lines[0].strip()
    meta: dict[str, str] = {}
    end_idx = None
    for i in range(1, len(lines)):
        if lines[i].strip() == delim:
            end_idx = i
            break
        line = lines[i].strip()
        if not line or line.startswith("#"):
            continue
        sep = "=" if delim == "+++" else ":"
        if sep in line:
            k, v = line.split(sep, 1)
            k = k.strip().lower()
            v = v.strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"'):
                v = v[1:-1]
            meta[k] = v

    if end_idx is None:
        return {}, raw
    body = "\n".join(lines[end_idx + 1 :]).lstrip("\n")
    return meta, body


INLINE_MATH_RE = re.compile(r"(?<!\\)\$(?!\s)([^$\n]+?)(?<!\s)\$")


def has_inline_math(text: str) -> bool:
    return bool(INLINE_MATH_RE.search(text))


def strip_math_delims(text: str) -> str:
    return INLINE_MATH_RE.sub(r"\1", text)


def enhance_headings_and_code(html_out: str) -> tuple[str, list[Heading]]:
    """Inject stable Turkish slugs & anchors into h1/h2/h3 and wrap <pre> blocks for copy button."""
    headings: list[Heading] = []
    used_slugs: dict[str, int] = {}

    def replace_heading(match: re.Match[str]) -> str:
        level = int(match.group(1))
        inner = match.group(2)
        plain = re.sub(r"<[^>]+>", "", inner)
        plain = html.unescape(plain).replace("$", "")
        base = slugify(plain)
        count = used_slugs.get(base, 0)
        used_slugs[base] = count + 1
        slug = base if count == 0 else f"{base}-{count + 1}"
        headings.append(Heading(level=level, slug=slug, inner_html=inner))
        return (
            f'<h{level} id="{slug}">'
            f'<a class="heading-anchor" href="#{slug}" aria-hidden="true">#</a>'
            f"{inner}</h{level}>"
        )

    html_out = re.sub(r"<h([123])>(.*?)</h\1>", replace_heading, html_out, flags=re.S)
    html_out = re.sub(
        r"(<pre><code[^>]*>.*?</code></pre>)",
        r'<div class="code-block">\1<button class="copy-btn" type="button" aria-label="Kodu kopyala">kopyala</button></div>',
        html_out,
        flags=re.S,
    )
    return html_out, headings


def render_markdown_with_math(md_text: str) -> tuple[str, list[Heading], bool, bool]:
    """Protect LaTeX math from Markdown mangling while ignoring code blocks."""
    placeholders: dict[str, str] = {}
    counter = 0

    def stash(expr: str) -> str:
        nonlocal counter
        token = f"MATHPLACEHOLDER{counter}END"
        counter += 1
        placeholders[token] = expr
        return token

    out: list[str] = []
    i = 0
    n = len(md_text)
    in_fence = False
    fence_char = ""

    while i < n:
        if (i == 0 or md_text[i - 1] == "\n") and md_text[i : i + 3] in ("```", "~~~"):
            fc = md_text[i]
            line_end = md_text.find("\n", i)
            if line_end == -1:
                line_end = n
            if not in_fence:
                in_fence = True
                fence_char = fc
            elif fc == fence_char:
                in_fence = False
                fence_char = ""
            out.append(md_text[i:line_end])
            i = line_end
            continue

        if in_fence:
            out.append(md_text[i])
            i += 1
            continue

        if md_text[i] == "`":
            tick_len = 0
            while i + tick_len < n and md_text[i + tick_len] == "`":
                tick_len += 1
            ticks = "`" * tick_len
            close = md_text.find(ticks, i + tick_len)
            if close != -1:
                out.append(md_text[i : close + tick_len])
                i = close + tick_len
                continue
            out.append(ticks)
            i += tick_len
            continue

        if md_text[i] == "\\" and i + 1 < n and md_text[i + 1] == "$":
            out.append("\\$")
            i += 2
            continue

        if md_text[i : i + 2] == "$$":
            close = md_text.find("$$", i + 2)
            if close != -1:
                out.append(stash(md_text[i : close + 2]))
                i = close + 2
                continue

        if md_text[i] == "$" and i + 1 < n and md_text[i + 1] not in (" ", "\t", "\n", "$"):
            j = i + 1
            found = -1
            while j < n and md_text[j] != "\n":
                if md_text[j] == "\\" and j + 1 < n:
                    j += 2
                    continue
                if md_text[j] == "$" and md_text[j - 1] not in (" ", "\t"):
                    found = j
                    break
                j += 1
            if found != -1:
                out.append(stash(md_text[i : found + 1]))
                i = found + 1
                continue

        out.append(md_text[i])
        i += 1

    protected_md = "".join(out)
    html_out = markdown.markdown(
        protected_md,
        extensions=["fenced_code", "tables", "footnotes", "sane_lists", "smarty"],
    )

    for token, expr in placeholders.items():
        safe_expr = html.escape(expr, quote=False)
        html_out = html_out.replace(token, safe_expr)

    html_out, headings = enhance_headings_and_code(html_out)
    has_math = len(placeholders) > 0
    has_code = "<pre><code" in html_out
    return html_out, headings, has_math, has_code


def load_posts(include_drafts: bool = False) -> list[Post]:
    posts: list[Post] = []
    if not POSTS_DIR.exists():
        return posts

    for path in sorted(POSTS_DIR.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        meta, body = parse_frontmatter(raw)
        is_draft = meta.get("draft", "false").lower() == "true"
        if is_draft and not include_drafts:
            continue

        title = meta.get("title") or path.stem.replace("-", " ").title()
        date_str = meta.get("date", "")
        try:
            post_date = dt.date.fromisoformat(date_str[:10])
        except ValueError:
            post_date = dt.date.fromtimestamp(path.stat().st_mtime)

        html_body, headings, has_math, has_code = render_markdown_with_math(body)

        description = meta.get("description", "").strip()
        if not description:
            plain = re.sub(r"<[^>]+>", " ", html_body)
            plain = re.sub(r"\s+", " ", plain).strip()
            description = (plain[:155].rsplit(" ", 1)[0] + "...") if len(plain) > 160 else plain

        posts.append(
            Post(
                slug=path.stem,
                title=title,
                date=post_date,
                description=description,
                draft=is_draft,
                html_body=html_body,
                headings=headings,
                has_math=has_math,
                has_code=has_code,
            )
        )

    posts.sort(key=lambda p: (p.date, p.slug), reverse=True)
    return posts


def style_version() -> str:
    css = STATIC_DIR / "style.css"
    if not css.exists():
        return "0"
    return hashlib.md5(css.read_bytes()).hexdigest()[:8]


def render_page(
    *,
    title: str,
    description: str,
    content: str,
    root_prefix: str,
    is_post: bool = False,
    has_math: bool = False,
    has_code: bool = False,
    extra_script: str = "",
) -> str:
    clean_title = strip_math_delims(title)
    full_title = SITE["title"] if clean_title == SITE["title"] else f"{clean_title} — {SITE['title']}"

    katex_head = ""
    if has_math:
        katex_head = """
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css" crossorigin="anonymous">
  <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js" crossorigin="anonymous"></script>
  <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js" crossorigin="anonymous"
    onload="renderMathInElement(document.body,{delimiters:[{left:'$$',right:'$$',display:true},{left:'$',right:'$',display:false}],throwOnError:false});"></script>"""

    code_head = ""
    if has_code:
        code_head = """
  <script defer src="https://cdn.jsdelivr.net/gh/highlightjs/cdn-release@11.10.0/build/highlight.min.js" crossorigin="anonymous"
    onload="hljs.highlightAll();"></script>"""

    social_html = "\n".join(
        f'        <a href="{html.escape(url if url.startswith("http") else root_prefix + url)}" '
        f'aria-label="{html.escape(label)}" title="{html.escape(label)}"'
        f'{" target=\"_blank\" rel=\"noopener noreferrer\"" if url.startswith("http") else ""}>'
        f'{ICONS[icon]}</a>'
        for label, url, icon in SITE["social"]
    )

    if is_post:
        masthead_left = (
            f'<a class="back-link" id="back-link" href="{root_prefix}index.html">'
            f'<span class="arrow">&larr;</span><span>{html.escape(SITE["title"])}</span></a>'
        )
        progress_bar = '  <div class="read-progress" id="read-progress" aria-hidden="true"></div>\n'
    else:
        masthead_left = f'<a class="site-brand" href="{root_prefix}index.html">{html.escape(SITE["title"])}</a>'
        progress_bar = ""

    year = dt.date.today().year

    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(full_title)}</title>
  <meta name="description" content="{html.escape(description)}">
  <link rel="alternate" type="application/rss+xml" title="{html.escape(SITE['title'])}" href="{root_prefix}index.xml">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;0,6..72,600;1,6..72,400&display=swap">
  <script>
    (function(){{
      if (localStorage.getItem('theme') === 'light') {{
        document.documentElement.setAttribute('data-theme', 'light');
      }}
    }})();
  </script>
  <link rel="stylesheet" href="{root_prefix}static/style.css?v={style_version()}">{katex_head}{code_head}
</head>
<body>
{progress_bar}  <header class="masthead">
    <div class="shell masthead-inner">
      {masthead_left}
      <button class="theme-toggle" id="theme-toggle" type="button" aria-label="Temayı değiştir (t)" title="Temayı değiştir (t)">
        {ICONS['sun']}{ICONS['moon']}
      </button>
    </div>
  </header>

  <main>
    <div class="shell">
{content}
    </div>
  </main>

  <footer class="site-footer">
    <div class="shell">
      <div class="footer-inner">
        <div class="social-links">
{social_html}
        </div>
        <p class="footer-meta">&copy; {year}</p>
      </div>
    </div>
  </footer>

  <script>
    (function(){{
      function toggleTheme() {{
        var root = document.documentElement;
        var isLight = root.getAttribute('data-theme') === 'light';
        if (isLight) {{
          root.removeAttribute('data-theme');
          localStorage.setItem('theme', 'dark');
        }} else {{
          root.setAttribute('data-theme', 'light');
          localStorage.setItem('theme', 'light');
        }}
      }}
      document.getElementById('theme-toggle').addEventListener('click', toggleTheme);
      document.addEventListener('keydown', function(e) {{
        if (e.metaKey || e.ctrlKey || e.altKey) return;
        var tag = (e.target && e.target.tagName) || '';
        if (tag === 'INPUT' || tag === 'TEXTAREA') return;
        if (e.key === 't') toggleTheme();
      }});
{extra_script}
    }})();
  </script>
</body>
</html>
"""


INDEX_SCRIPT = """
      var entries = Array.prototype.slice.call(document.querySelectorAll('.entry'));
      var idx = -1;
      function focusEntry(next) {
        if (!entries.length) return;
        if (idx >= 0) entries[idx].classList.remove('kbd-focus');
        idx = (next + entries.length) % entries.length;
        entries[idx].classList.add('kbd-focus');
        entries[idx].scrollIntoView({ block: 'nearest' });
      }
      document.addEventListener('keydown', function(e) {
        if (e.metaKey || e.ctrlKey || e.altKey) return;
        if (e.key === 'j' || e.key === 'ArrowDown') { e.preventDefault(); focusEntry(idx + 1); }
        else if (e.key === 'k' || e.key === 'ArrowUp') { e.preventDefault(); focusEntry(idx <= 0 ? entries.length - 1 : idx - 1); }
        else if (e.key === 'Enter' && idx >= 0) {
          var link = entries[idx].querySelector('a');
          if (link) window.location.href = link.getAttribute('href');
        }
      });
"""


POST_SCRIPT = """
      // Reading progress hairline
      var bar = document.getElementById('read-progress');
      function updateProgress() {
        if (!bar) return;
        var max = document.documentElement.scrollHeight - window.innerHeight;
        var pct = max > 0 ? Math.min(100, Math.max(0, (window.scrollY / max) * 100)) : 0;
        bar.style.width = pct.toFixed(2) + '%';
      }
      window.addEventListener('scroll', updateProgress, { passive: true });
      window.addEventListener('resize', updateProgress, { passive: true });
      updateProgress();

      // Esc returns to index
      document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') {
          var back = document.getElementById('back-link');
          if (back) window.location.href = back.getAttribute('href');
        }
      });

      // Marginal TOC active section tracking
      var tocLinks = Array.prototype.slice.call(document.querySelectorAll('.margin-toc a'));
      if (tocLinks.length && 'IntersectionObserver' in window) {
        var byId = {};
        tocLinks.forEach(function(a) { byId[a.getAttribute('href').slice(1)] = a; });
        var headings = tocLinks.map(function(a) { return document.getElementById(a.getAttribute('href').slice(1)); }).filter(Boolean);
        var activeId = headings[0] ? headings[0].id : '';
        function setActive(id) {
          if (!id || !byId[id]) return;
          activeId = id;
          tocLinks.forEach(function(a) { a.classList.toggle('active', a === byId[id]); });
        }
        setActive(activeId);
        var obs = new IntersectionObserver(function(items) {
          items.forEach(function(item) {
            if (item.isIntersecting) setActive(item.target.id);
          });
        }, { rootMargin: '-10% 0px -75% 0px' });
        headings.forEach(function(h) { obs.observe(h); });
      }

      // Copy code buttons
      document.querySelectorAll('.copy-btn').forEach(function(btn) {
        btn.addEventListener('click', function() {
          var code = btn.parentElement.querySelector('code');
          if (!code || !navigator.clipboard) return;
          navigator.clipboard.writeText(code.textContent).then(function() {
            btn.textContent = 'kopyalandı';
            btn.classList.add('copied');
            setTimeout(function() {
              btn.textContent = 'kopyala';
              btn.classList.remove('copied');
            }, 1500);
          });
        });
      });
"""


def render_ledger(posts: list[Post], link_prefix: str) -> str:
    by_year: dict[int, list[Post]] = {}
    for p in posts:
        by_year.setdefault(p.date.year, []).append(p)

    groups: list[str] = []
    for year in sorted(by_year.keys(), reverse=True):
        rows = []
        for p in by_year[year]:
            draft = '<span class="draft-tag">taslak</span>' if p.draft else ""
            rows.append(
                f'          <li class="entry">\n'
                f'            <a class="entry-link" href="{link_prefix}{p.slug}/index.html">\n'
                f'              <span class="entry-title">{html.escape(p.title)}{draft}</span>\n'
                f'              <time class="entry-date" datetime="{p.date.isoformat()}">{format_date_short(p.date)}</time>\n'
                f'            </a>\n'
                f'          </li>'
            )
        groups.append(
            f'      <section class="year-group" aria-label="{year}">\n'
            f'        <div class="year-label">{year}</div>\n'
            f'        <ul class="entry-list">\n'
            + "\n".join(rows)
            + "\n        </ul>\n      </section>"
        )

    return '    <div class="ledger">\n' + "\n".join(groups) + "\n    </div>"


def render_margin_toc(headings: list[Heading]) -> str:
    if len(headings) < 2:
        return ""
    min_level = min(h.level for h in headings)
    items = "\n".join(
        f'          <li class="toc-depth-{min(2, h.level - min_level)}"><a href="#{h.slug}">{h.inner_html}</a></li>'
        for h in headings
    )
    return (
        '      <aside class="margin-toc" aria-label="İçindekiler">\n'
        "        <ul>\n"
        f"{items}\n"
        "        </ul>\n"
        "      </aside>\n"
    )


def build_rss(posts: list[Post]) -> str:
    items = []
    for p in posts[:20]:
        link = f"{SITE['url']}/posts/{p.slug}/"
        pub_dt = dt.datetime(p.date.year, p.date.month, p.date.day, tzinfo=dt.timezone.utc)
        items.append(
            f"""    <item>
      <title>{html.escape(strip_math_delims(p.title))}</title>
      <link>{link}</link>
      <guid>{link}</guid>
      <pubDate>{format_datetime(pub_dt)}</pubDate>
      <description>{html.escape(p.description)}</description>
    </item>"""
        )
    return f"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0">
  <channel>
    <title>{html.escape(SITE['title'])}</title>
    <link>{SITE['url']}/</link>
    <description>{html.escape(SITE['meta_description'])}</description>
    <language>tr</language>
{chr(10).join(items)}
  </channel>
</rss>
"""


def build(include_drafts: bool = False) -> list[Post]:
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True)

    if STATIC_DIR.exists():
        shutil.copytree(STATIC_DIR, OUT_DIR / "static")

    posts = load_posts(include_drafts=include_drafts)

    index_has_math = any(has_inline_math(p.title) for p in posts)

    # 1. Homepage (immediate editorial index)
    (OUT_DIR / "index.html").write_text(
        render_page(
            title=SITE["title"],
            description=SITE["meta_description"],
            content=render_ledger(posts, "posts/"),
            root_prefix="",
            has_math=index_has_math,
            extra_script=INDEX_SCRIPT,
        ),
        encoding="utf-8",
    )

    # 2. /posts/index.html (mirrors homepage cleanly for direct /posts/ links)
    posts_out = OUT_DIR / "posts"
    posts_out.mkdir(parents=True, exist_ok=True)
    (posts_out / "index.html").write_text(
        render_page(
            title=SITE["title"],
            description=SITE["meta_description"],
            content=render_ledger(posts, ""),
            root_prefix="../",
            has_math=index_has_math,
            extra_script=INDEX_SCRIPT,
        ),
        encoding="utf-8",
    )

    # 3. Single post pages
    for post in posts:
        draft = '<span class="draft-tag">taslak</span>' if post.draft else ""
        toc_html = render_margin_toc(post.headings)
        article_html = f"""{toc_html}      <article>
        <header class="post-header">
          <h1 class="post-title">{html.escape(post.title)}{draft}</h1>
          <time class="post-date" datetime="{post.date.isoformat()}">{format_date_full(post.date)}</time>
        </header>

        <div class="prose">
{post.html_body}
        </div>

        <div class="post-end" aria-hidden="true">&middot; &middot; &middot;</div>
      </article>"""

        post_dir = posts_out / post.slug
        post_dir.mkdir(parents=True, exist_ok=True)
        (post_dir / "index.html").write_text(
            render_page(
                title=post.title,
                description=post.description,
                content=article_html,
                root_prefix="../../",
                is_post=True,
                has_math=post.has_math or has_inline_math(post.title),
                has_code=post.has_code,
                extra_script=POST_SCRIPT,
            ),
            encoding="utf-8",
        )

    # 4. RSS & 404
    (OUT_DIR / "index.xml").write_text(build_rss(posts), encoding="utf-8")
    not_found = """      <section class="not-found">
        <h1>404</h1>
        <p>Aradığın sayfa burada değil.</p>
        <a href="/">&larr; Yazılara dön</a>
      </section>"""
    (OUT_DIR / "404.html").write_text(
        render_page(
            title="404",
            description="Sayfa bulunamadı",
            content=not_found,
            root_prefix="/",
        ),
        encoding="utf-8",
    )

    print(f"Built {len(posts)} post(s) -> {OUT_DIR}")
    return posts


def create_new_post(title: str) -> None:
    POSTS_DIR.mkdir(parents=True, exist_ok=True)
    slug = slugify(title)
    path = POSTS_DIR / f"{slug}.md"
    if path.exists():
        raise SystemExit(f"File already exists: {path}")
    today = dt.date.today().isoformat()
    path.write_text(
        f"---\ntitle: {title}\ndate: {today}\n---\n\n",
        encoding="utf-8",
    )
    print(f"Created: {path}")


def serve(port: int) -> None:
    os.chdir(OUT_DIR)

    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, fmt: str, *args: object) -> None:
            print(f"[serve] {self.address_string()} - {fmt % args}")

    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("127.0.0.1", port), QuietHandler) as httpd:
        print(f"Serving at http://127.0.0.1:{port} (Press Ctrl+C to stop)")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Minimal static blog generator")
    parser.add_argument("--drafts", action="store_true", help="Include draft posts (draft: true)")
    parser.add_argument("--serve", action="store_true", help="Serve the built site locally")
    parser.add_argument("--port", type=int, default=8000, help="Local server port (default: 8000)")
    parser.add_argument("--new", metavar="TITLE", help="Create a new post scaffold")
    args = parser.parse_args()

    if args.new:
        create_new_post(args.new)
        return

    build(include_drafts=args.drafts)
    if args.serve:
        serve(args.port)


if __name__ == "__main__":
    main()
