#!/usr/bin/env python3
"""Static site generator for me.haoz.uk.

Reads content/*.json and templates/index.html (zero third-party dependencies),
validates the data, generates static index.html and sitemap.xml.

Usage:
  python3 build.py --write   Write index.html and sitemap.xml
  python3 build.py --check   Verify generated files match disk (for CI)
"""

from __future__ import annotations

import argparse
import datetime
import html
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONTENT_DIR = ROOT / "content"
TEMPLATE_PATH = ROOT / "templates" / "index.html"
INDEX_PATH = ROOT / "index.html"
SITEMAP_PATH = ROOT / "sitemap.xml"

VALID_STATUSES = {"peer-reviewed", "preprint", "tech-report", "workshop"}
SECTION_IDS = {"top", "main", "about", "news", "publications", "education"}
NEWS_COLLAPSE_AFTER = 8

CONFERENCE_FULL_NAMES = {
    "CVPR": "Proceedings of the IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)",
    "ICCV": "Proceedings of the IEEE/CVF International Conference on Computer Vision (ICCV)",
    "ECCV": "Proceedings of the European Conference on Computer Vision (ECCV)",
    "ICML": "Proceedings of the International Conference on Machine Learning (ICML)",
    "NeurIPS": "Advances in Neural Information Processing Systems (NeurIPS)",
    "ICLR": "International Conference on Learning Representations (ICLR)",
    "AAAI": "Proceedings of the AAAI Conference on Artificial Intelligence (AAAI)",
    "ACL": "Proceedings of the Association for Computational Linguistics (ACL)",
}


def load_json(name: str):
    return json.loads((CONTENT_DIR / name).read_text(encoding="utf-8"))


def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def validate(site: dict, news: list[dict], pubs: list[dict]) -> list[str]:
    warnings: list[str] = []
    seen_ids: set[str] = set()

    for idx, p in enumerate(pubs):
        pid = p.get("id", "").strip()
        if not pid or not re.fullmatch(r"[a-z0-9_-]+", pid):
            raise ValueError(f"pubs[{idx}]: invalid id {pid!r}")
        if pid in seen_ids:
            raise ValueError(f"pubs[{idx}]: duplicate id {pid!r}")
        seen_ids.add(pid)

        status = p.get("status")
        if status not in VALID_STATUSES:
            raise ValueError(f"pubs[{pid}]: invalid status {status!r}")
        if not p.get("title"):
            raise ValueError(f"pubs[{pid}]: missing title")
        if not p.get("authors"):
            raise ValueError(f"pubs[{pid}]: missing authors")
        venue = p.get("venue") or {}
        if not venue.get("name") or not venue.get("year"):
            raise ValueError(f"pubs[{pid}]: venue requires name and year")
        if not isinstance(p.get("year"), int):
            raise ValueError(f"pubs[{pid}]: year must be an integer")

        links = p.get("links") or {}
        if not links:
            warnings.append(f"WARN: publication '{pid}' has no external links.")
        for label, url in links.items():
            if not (url.startswith("https://") or url.startswith("http://")):
                raise ValueError(f"pubs[{pid}].links[{label}]: invalid URL {url!r}")

    valid_targets = seen_ids | SECTION_IDS

    def check_anchors(fragment: str, source: str) -> None:
        for target in re.findall(r'href="#([^"]+)"', fragment):
            if target not in valid_targets:
                raise ValueError(f"{source}: broken internal anchor '#{target}'")

    check_anchors(site["bio"]["lead"], "site.bio.lead")
    for i, para in enumerate(site["bio"]["paragraphs"]):
        check_anchors(para, f"site.bio.paragraphs[{i}]")
    for i, item in enumerate(news):
        check_anchors(item["html"], f"news[{i}].html")

    return warnings


def format_bibtex_authors(pub: dict) -> str:
    clean = [a for a in pub["authors"] if a != "…"]
    joined = " and ".join(clean)
    if pub.get("authorsSuffix") == "et al.":
        joined += " and others"
    return joined


def generate_bibtex(pub: dict) -> str:
    if pub.get("bibtex"):
        return pub["bibtex"].strip()

    pid = pub["id"]
    title = pub["title"]
    authors = format_bibtex_authors(pub)
    venue_name = pub["venue"]["name"]
    year = pub["venue"]["year"]
    status = pub["status"]
    arxiv_id = pub.get("arxivId")

    if status in {"peer-reviewed", "workshop"}:
        booktitle = CONFERENCE_FULL_NAMES.get(venue_name, venue_name)
        lines = [
            f"@inproceedings{{{pid},",
            f"  title     = {{{{{title}}}}},",
            f"  author    = {{{authors}}},",
            f"  booktitle = {{{booktitle}}},",
            f"  year      = {{{year}}}",
            "}",
        ]
    elif arxiv_id:
        lines = [
            f"@misc{{{pid},",
            f"  title         = {{{title}}},",
            f"  author        = {{{authors}}},",
            f"  year          = {{{year}}},",
            f"  eprint        = {{{arxiv_id}}},",
            f"  archivePrefix = {{arXiv}},",
            f"  url           = {{https://arxiv.org/abs/{arxiv_id}}}",
            "}",
        ]
    else:
        lines = [
            f"@misc{{{pid},",
            f"  title  = {{{title}}},",
            f"  author = {{{authors}}},",
            f"  year   = {{{year}}}",
            "}",
        ]
    return "\n".join(lines)


def render_authors(pub: dict, self_name: str) -> str:
    parts: list[str] = []
    for author in pub["authors"]:
        if author == "…":
            parts.append('<span class="ellipsis" aria-hidden="true">…</span>')
        elif author == self_name:
            parts.append(f'<strong class="me">{esc(author)}</strong>')
        else:
            parts.append(esc(author))
    out = ", ".join(parts)
    # Clean comma around ellipsis: "A, B, …, C" -> "A, B, …, C" (fine)
    if pub.get("authorsSuffix"):
        out += f" {esc(pub['authorsSuffix'])}"
    return out


def render_news_items(items: list[dict]) -> str:
    rows: list[str] = []
    prev_year: int | None = None
    for item in items:
        year = item.get("year")
        cls = ' class="year-break"' if (prev_year is not None and year != prev_year) else ""
        prev_year = year
        rows.append(
            f'          <li{cls}>'
            f'<span class="news-date">{esc(item["date"])}</span>'
            f'<span class="news-text">{item["html"]}</span>'
            f'</li>'
        )
    return "\n".join(rows)


def render_publication(pub: dict, self_name: str) -> str:
    pid = pub["id"]
    links = pub.get("links") or {}
    title_url = links.get("arXiv") or links.get("Project") or links.get("Code")
    if title_url:
        title_html = (
            f'<a href="{esc(title_url)}" target="_blank" rel="noopener">{esc(pub["title"])}</a>'
        )
    else:
        title_html = esc(pub["title"])

    authors_html = render_authors(pub, self_name)

    venue_label = f'{pub["venue"]["name"]} {pub["venue"]["year"]}'
    is_peer = pub["status"] in {"peer-reviewed", "workshop"}
    venue_cls = "venue peer" if is_peer else "venue"
    meta_left = [f'<span class="{venue_cls}">{esc(venue_label)}</span>']
    if pub.get("role"):
        meta_left.append(f'<span class="pub-role">{esc(pub["role"])}</span>')

    link_items: list[str] = []
    for label, url in links.items():
        link_items.append(
            f'<a class="pub-link" href="{esc(url)}" target="_blank" rel="noopener">{esc(label)}</a>'
        )
    bib_id = f"bib-{pid}"
    link_items.append(
        f'<button class="pub-link bib-toggle" type="button" aria-expanded="false" '
        f'aria-controls="{esc(bib_id)}">BibTeX</button>'
    )

    extra: list[str] = []
    if pub.get("tldr"):
        extra.append(f'              <p class="pub-tldr">{esc(pub["tldr"])}</p>')
    if pub.get("note"):
        extra.append(f'              <p class="pub-note">{esc(pub["note"])}</p>')

    bibtex_text = generate_bibtex(pub)
    bib_block = (
        f'              <div class="bibtex-panel" id="{esc(bib_id)}" hidden>\n'
        f'                <div class="bibtex-bar">\n'
        f'                  <span class="bibtex-label">BibTeX</span>\n'
        f'                  <button class="bibtex-copy" type="button" data-copy-target="{esc(bib_id)}-code">Copy</button>\n'
        f'                </div>\n'
        f'                <pre id="{esc(bib_id)}-code"><code>{esc(bibtex_text)}</code></pre>\n'
        f'              </div>'
    )

    pub_cls = "pub has-tldr" if pub.get("tldr") else "pub"
    lines = [
        f'            <li class="{pub_cls}" id="{esc(pid)}">',
        f'              <h3 class="pub-title">{title_html}</h3>',
        f'              <p class="pub-authors">{authors_html}</p>',
        f'              <div class="pub-meta">',
        f'                <div class="pub-venue-group">{"".join(meta_left)}</div>',
        f'                <div class="pub-links">{"".join(link_items)}</div>',
        f'              </div>',
        *extra,
        bib_block,
        f'            </li>',
    ]
    return "\n".join(lines)


def render_publication_groups(pubs: list[dict], self_name: str) -> str:
    years = sorted({p["year"] for p in pubs}, reverse=True)
    groups: list[str] = []
    for year in years:
        year_pubs = [p for p in pubs if p["year"] == year]
        items_html = "\n".join(render_publication(p, self_name) for p in year_pubs)
        groups.append(
            f'          <div class="year-group">\n'
            f'            <div class="year-col" aria-label="Year {year}">{year}</div>\n'
            f'            <ol class="pub-list">\n'
            f'{items_html}\n'
            f'            </ol>\n'
            f'          </div>'
        )
    return "\n".join(groups)


def build_json_ld(site: dict, pubs: list[dict]) -> str:
    meta = site["meta"]
    profile = site["profile"]
    same_as = [l["url"] for l in profile["links"] if l.get("sameAs")]

    person = {
        "@type": "Person",
        "@id": f'{meta["url"]}/#person',
        "name": profile["name"],
        "alternateName": profile["zh"],
        "url": meta["url"],
        "email": f'mailto:{profile["email"]}',
        "jobTitle": meta["jobTitle"],
        "affiliation": {
            "@type": "CollegeOrUniversity",
            "name": meta["affiliation"],
        },
        "alumniOf": {
            "@type": "CollegeOrUniversity",
            "name": meta["affiliation"],
        },
        "knowsAbout": meta["knowsAbout"],
        "sameAs": same_as,
    }

    articles = []
    for idx, p in enumerate(pubs, start=1):
        links = p.get("links") or {}
        url = links.get("arXiv") or links.get("Project") or links.get("Code")
        item = {
            "@type": "ListItem",
            "position": idx,
            "item": {
                "@type": "ScholarlyArticle",
                "name": p["title"],
                "author": [
                    {"@type": "Person", "name": a}
                    for a in p["authors"]
                    if a != "…"
                ],
                "datePublished": str(p["year"]),
            },
        }
        if url:
            item["item"]["url"] = url
        articles.append(item)

    graph = {
        "@context": "https://schema.org",
        "@graph": [
            person,
            {
                "@type": "ItemList",
                "name": f'{profile["name"]} Publications',
                "itemListElement": articles,
            },
        ],
    }
    raw = json.dumps(graph, ensure_ascii=False, indent=2)
    return "\n".join(f"  {line}" for line in raw.splitlines())


def get_lastmod_date() -> str:
    try:
        out = subprocess.check_output(
            ["git", "log", "-1", "--format=%cs"],
            cwd=ROOT,
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", out):
            return out
    except Exception:
        pass
    return datetime.date.today().isoformat()


def render_sitemap(site: dict) -> str:
    url = site["meta"]["url"].rstrip("/") + "/"
    lastmod = site["meta"].get("lastmod") or get_lastmod_date()
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        "  <url>\n"
        f"    <loc>{esc(url)}</loc>\n"
        f"    <lastmod>{lastmod}</lastmod>\n"
        "    <priority>1.0</priority>\n"
        "  </url>\n"
        "</urlset>\n"
    )


def render_index(site: dict, news: list[dict], pubs: list[dict]) -> str:
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    meta = site["meta"]
    profile = site["profile"]
    self_name = profile["name"]

    rel_me = "\n".join(
        f'  <link rel="me" href="{esc(l["url"])}" />'
        for l in profile["links"]
        if l.get("sameAs")
    )

    hero_name = f'{esc(profile["name"])}<span class="name-zh" lang="zh">{esc(profile["zh"])}</span>'
    hero_interests = ' <span class="sep" aria-hidden="true">/</span> '.join(
        esc(t) for t in profile["interests"]
    )

    bio_lines = [f'            <p class="hero-lead">{site["bio"]["lead"]}</p>']
    for para in site["bio"]["paragraphs"]:
        bio_lines.append(f"            <p>{para}</p>")
    hero_bio = "\n".join(bio_lines)

    spec_rows = []
    for row in profile["spec"]:
        val = row["html"] if "html" in row else esc(row["text"])
        spec_rows.append(
            f'              <div class="spec-row">'
            f'<dt>{esc(row["label"])}</dt>'
            f'<dd>{val}</dd>'
            f'</div>'
        )
    spec_list = "\n".join(spec_rows)

    profile_links = []
    footer_links = []
    scholar_url = "https://scholar.google.com/"
    for link in profile["links"]:
        label = link["label"]
        url = link["url"]
        if "scholar" in label.lower():
            scholar_url = url
        is_mailto = url.startswith("mailto:")
        attrs = "" if is_mailto else ' target="_blank" rel="noopener"'
        if link.get("copyValue"):
            profile_links.append(
                f'              <li>'
                f'<a href="{esc(url)}">{esc(label)}</a>'
                f'<button class="copy-email" type="button" data-copy-text="{esc(link["copyValue"])}" '
                f'aria-label="Copy email address">copy</button>'
                f'</li>'
            )
        else:
            profile_links.append(
                f'              <li><a href="{esc(url)}"{attrs}>{esc(label)} ↗</a></li>'
            )
        footer_links.append(f'          <a href="{esc(url)}"{attrs}>{esc(label)}</a>')

    visible_news = news[:NEWS_COLLAPSE_AFTER]
    older_news = news[NEWS_COLLAPSE_AFTER:]
    news_html = render_news_items(visible_news)
    older_news_html = ""
    if older_news:
        older_news_html = (
            '        <details class="older-news">\n'
            '          <summary>Earlier updates</summary>\n'
            '          <ul class="news-log">\n'
            f'{render_news_items(older_news)}\n'
            '          </ul>\n'
            '        </details>'
        )

    pub_groups_html = render_publication_groups(pubs, self_name)

    edu_rows = []
    for edu in site["education"]:
        edu_rows.append(
            '          <li class="edu-row">\n'
            f'            <span class="edu-period">{esc(edu["period"])}</span>\n'
            '            <div class="edu-body">\n'
            f'              <h3 class="edu-role">{esc(edu["role"])}</h3>\n'
            f'              <p class="edu-org">{esc(edu["org"])}</p>\n'
            f'              <p class="edu-detail">{esc(edu["detail"])}</p>\n'
            '            </div>\n'
            '          </li>'
        )
    edu_html = "\n".join(edu_rows)

    footer_name = f'{esc(profile["name"])}<span class="name-zh" lang="zh">{esc(profile["zh"])}</span>'

    replacements = {
        "{{META_TITLE}}": esc(meta["title"]),
        "{{META_DESCRIPTION}}": esc(meta["description"]),
        "{{CANONICAL_URL}}": esc(meta["url"].rstrip("/") + "/"),
        "{{REL_ME_LINKS}}": rel_me,
        "{{SITE_NAME}}": esc(profile["name"]),
        "{{OG_TITLE}}": esc(meta["ogTitle"]),
        "{{OG_DESCRIPTION}}": esc(meta["ogDescription"]),
        "{{OG_IMAGE}}": esc(meta["ogImage"]),
        "{{JSON_LD}}": build_json_ld(site, pubs),
        "{{HERO_NAME}}": hero_name,
        "{{HERO_INTERESTS}}": hero_interests,
        "{{HERO_BIO}}": hero_bio,
        "{{SPEC_LIST}}": spec_list,
        "{{PROFILE_LINKS}}": "\n".join(profile_links),
        "{{NEWS_ITEMS}}": news_html,
        "{{OLDER_NEWS}}": older_news_html,
        "{{SCHOLAR_URL}}": esc(scholar_url),
        "{{PUBLICATION_GROUPS}}": pub_groups_html,
        "{{EDUCATION_ITEMS}}": edu_html,
        "{{FOOTER_NAME}}": footer_name,
        "{{COLOPHON}}": esc(site["colophon"]["note"]),
        "{{FOOTER_LINKS}}": "\n".join(footer_links),
    }

    rendered = template
    for key, val in replacements.items():
        rendered = rendered.replace(key, val)
    return rendered


def main() -> int:
    parser = argparse.ArgumentParser(description="Build static HTML for me.haoz.uk")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true", help="Write index.html and sitemap.xml")
    group.add_argument("--check", action="store_true", help="Verify generated output matches disk")
    args = parser.parse_args()

    site = load_json("site.json")
    news = load_json("news.json")
    pubs = load_json("pubs.json")

    warnings = validate(site, news, pubs)
    for w in warnings:
        print(w, file=sys.stderr)

    new_index = render_index(site, news, pubs)
    new_sitemap = render_sitemap(site)

    if args.write:
        INDEX_PATH.write_text(new_index, encoding="utf-8")
        SITEMAP_PATH.write_text(new_sitemap, encoding="utf-8")
        print(f"Wrote {INDEX_PATH.relative_to(ROOT)} and {SITEMAP_PATH.relative_to(ROOT)}")
        return 0

    mismatches = []
    if not INDEX_PATH.exists() or INDEX_PATH.read_text(encoding="utf-8") != new_index:
        mismatches.append("index.html")
    if not SITEMAP_PATH.exists() or SITEMAP_PATH.read_text(encoding="utf-8") != new_sitemap:
        mismatches.append("sitemap.xml")
    if mismatches:
        print(
            f"Out of sync: {', '.join(mismatches)}. Run `python3 build.py --write`.",
            file=sys.stderr,
        )
        return 1
    print("Build check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
