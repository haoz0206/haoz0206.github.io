# Hao Zhong · 钟好

Personal academic homepage at **[me.haoz.uk](https://me.haoz.uk)**.
A static HTML/CSS/JavaScript site hosted on GitHub Pages with zero third-party
runtime or build dependencies. Content lives in structured JSON files under
`content/` and is statically pre-rendered into `index.html` by `build.py`.

## Local preview

Build and serve from the repository root:

```bash
python3 build.py --write
python3 -m http.server 8000 --bind 127.0.0.1
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) and refresh after edits.
Use `?theme=light` or `?theme=dark` to preview a theme; otherwise the page
uses the saved preference or system theme.

Work locally and review the result before publishing. A push to **`master`**
updates the public website; publish only after the owner approves the final
version. See [DEPLOYMENT.md](DEPLOYMENT.md) for DNS, HTTPS, and release setup.

## File structure

```text
.
├── content/
│   ├── site.json               Profile, biography, spec sheet, education, SEO metadata
│   ├── news.json               News items (newest first, with anchors to publications)
│   └── pubs.json               Publications (pure text, reverse-chronological by year)
├── templates/
│   └── index.html              HTML shell template for static pre-rendering
├── build.py                    Zero-dependency static builder & validator (--write / --check)
├── index.html                  Generated static HTML (committed for GitHub Pages)
├── css/
│   └── style.css               Design tokens, typography, Swiss grid, themes, responsive rules
├── js/
│   └── enhance.js              Progressive enhancements (theme toggle, BibTeX/email copy, scrollspy)
├── assets/fonts/               Self-hosted woff2 subsets with SIL OFL licenses
│   ├── HankenGrotesk-normal-latin.woff2
│   ├── HankenGrotesk-italic-latin.woff2
│   ├── JetBrainsMono-normal-latin.woff2
│   └── LXGWWenKai-name.woff2   Two-glyph subset for the Chinese name (霞鹜文楷)
├── assets/img/
│   ├── favicon.svg             Browser icon (monochrome HZ + brick-red bar)
│   ├── favicon-32.png          PNG fallback icon
│   ├── apple-touch-icon.png    iOS home-screen icon
│   └── og.png                  Social sharing card (1200×630)
├── CNAME                       GitHub Pages custom domain
├── .nojekyll                   Serve files without Jekyll processing
├── robots.txt                  Crawler policy and sitemap location
├── sitemap.xml                 Generated canonical URL and lastmod date
├── README.md                   Content maintenance and local preview
└── DEPLOYMENT.md               Publishing, DNS, HTTPS, troubleshooting
```

## Content maintenance

Edit the JSON files under `content/`, then run `python3 build.py --write` to
regenerate `index.html` and `sitemap.xml`:

| File | Contents |
| --- | --- |
| `content/site.json` | Name, spec-sheet details, links, bio lead & paragraphs, education, colophon, SEO metadata |
| `content/news.json` | Newest-first updates (`date`, `year`, `html`). Entries beyond the first six fold automatically under *Earlier updates*. |
| `content/pubs.json` | Reverse-chronological publications grouped by `year`. Publications are text-only by design (no thumbnails). |

### Publications schema

Each entry in `content/pubs.json` has:

- `id`: unique BibTeX key and anchor target (e.g. `zhong2026reasonmatch`).
- `title`, `authors` (array of names; exact `"Hao Zhong"` is emphasized automatically), optional `authorsSuffix` (e.g. `"et al."`).
- `venue`: `{ "name": "CVPR", "year": 2026 }`, `status` (`"peer-reviewed"`, `"preprint"`, `"tech-report"`, or `"workshop"`), optional `role` (`"Poster"`, `"Oral"`, etc.), and `year`.
- Optional `tldr` (concise one-sentence highlight), `note`, `arxivId`, and `links` (`arXiv`, `Code`, `Project`).
- BibTeX entries and JSON-LD `ScholarlyArticle` metadata are generated automatically by `build.py`.

### Typography and brand assets

Self-hosted subsets in `assets/fonts/`: `Hanken Grotesk` for headings and body
prose, `JetBrains Mono` for section indices, dates, venues, links, and BibTeX,
and `LXGW WenKai` (two glyphs) for `钟好`. The owner has chosen
not to show a portrait or paper thumbnails.

### Before publishing

- Run `python3 build.py --write` and verify with `python3 build.py --check`.
- Run `node --check js/enhance.js` and `git diff --check`.
- Preview wide and narrow layouts, light and dark modes, BibTeX copy, and News-to-Publication anchor jumps.

## Content follow-ups

- Add a CV or additional profile links when ready.
- Add Code links for *LivingSwap* and *NoTVLA* once public implementations are released.
