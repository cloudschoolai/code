#!/usr/bin/env python3
"""Static site generator for code.cloudschool.ai (stdlib only).

Edit site/ and public/snippets/, never public/*.html by hand, then run:  python3 scripts/build.py

site/site.json        site name, domain, nav, SEO text and the four language categories
public/snippets/      the downloadable files; category pages show their content
site/lessons/NN-slug.html
                      one lesson each. First line is a JSON comment:
                      <!-- {"title": "...", "summary": "...", "minutes": 10} -->
site/github.json      the GitHub section, see scripts/github_index.py. With --refresh-github the build first asks
                      GitHub for the current list of public repositories; Cloudflare does that on every deploy.

The CSAI-BRAND <head> block and the CSAI-NETWORK bar are written by
github.com/cloudschoolai/sitemap network/build.py. This script copies both blocks from the
current public/index.html into every page it writes, so a rebuild never drops them.
Also writes sitemap.xml, llms.txt and 404.html. robots.txt, humans.txt, .well-known/security.txt and the
IndexNow key file come from sitemap network/seo.py (this repo is listed in its OWN_SITEMAP set).
"""
import datetime as dt
import html
import json
import os
import re
import subprocess
import sys
import zipfile

import github_index

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "site")
PUB = os.path.join(ROOT, "public")
TODAY = dt.date.today()

BRAND_RE = re.compile(r"<!-- CSAI-BRAND:START.*?<!-- CSAI-BRAND:END -->\n?", re.S)
NET_RE = re.compile(r"<!-- CSAI-NETWORK:START.*?<!-- CSAI-NETWORK:END -->\n?", re.S)
# What i18n/greek.py adds to the English pages: the EN/EL switch and the hreflang links
GREEK_RE = re.compile(r'<!-- CSAI-LANG:START -->.*?<!-- CSAI-LANG:END -->|\n[ \t]*<link rel="alternate" hreflang="[^>]*>', re.S)


def e(s):
    return html.escape(s, quote=True)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    """Write the file and tell whether its content is new."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path) and GREEK_RE.sub("", read(path)) == text:
        return False
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return True


def existing_blocks():
    idx = os.path.join(PUB, "index.html")
    if not os.path.exists(idx):
        return "", ""
    t = read(idx)
    b = BRAND_RE.search(t)
    n = NET_RE.search(t)
    return (b.group(0) if b else ""), (n.group(0) if n else "")


def load_lessons():
    folder = os.path.join(DATA, "lessons")
    out = []
    for name in sorted(os.listdir(folder)):
        if not name.endswith(".html"):
            continue
        raw = read(os.path.join(folder, name))
        m = re.match(r"\s*<!--\s*(\{.*?\})\s*-->\s*", raw, re.S)
        if not m:
            raise SystemExit(f"{name}: first line must be a JSON comment")
        meta = json.loads(m.group(1))
        slug = re.sub(r"^\d+-", "", name[:-5])
        body = raw[m.end():]
        # Table of contents from <h2 id="...">
        toc = re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', body)
        out.append({"slug": slug, "body": body, "toc": toc, **meta})
    return out


def page(site, brand, net, *, title, desc, path, crumbs, body, jsonld=None, noindex=False, script=None):
    url = f"https://{site['domain']}{path}"
    hrefs = [h for _, h in site["nav"]]
    def active(href):
        if href == path:
            return True
        if href == "/" or not path.startswith(href):
            return False
        # only the most specific matching nav item is marked as current
        return not any(h != href and h.startswith(href) and path.startswith(h) for h in hrefs)
    cur = ' aria-current="page"'
    nav = "".join(
        f'<a href="{e(href)}"{cur if active(href) else ""}>{e(label)}</a>'
        for label, href in site["nav"]
    )
    parent = site["parent"]
    crumb_html = ""
    if crumbs:
        items = "".join(
            f'<li><a href="{e(h)}">{e(t)}</a></li>' if h else f'<li aria-current="page">{e(t)}</li>'
            for t, h in crumbs
        )
        crumb_html = f'<nav class="crumbs container" aria-label="Breadcrumb"><ol>{items}</ol></nav>'
    ld = ""
    if jsonld:
        ld = '  <script type="application/ld+json">\n' + json.dumps(jsonld, indent=2, ensure_ascii=False) + "\n  </script>\n"
    extra = f'  <script src="{e(script)}" defer></script>\n' if script else ""
    robots = '  <meta name="robots" content="noindex">\n' if noindex else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{e(title)}</title>
  <meta name="description" content="{e(desc)}">
{robots}  <link rel="canonical" href="{e(url)}">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="CloudSchool.ai">
  <meta property="og:title" content="{e(title)}">
  <meta property="og:description" content="{e(desc)}">
  <meta property="og:url" content="{e(url)}">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="alternate" type="text/plain" title="llms.txt" href="/llms.txt">
  <script src="/assets/js/theme.js"></script>
  <link rel="stylesheet" href="/assets/css/site.css">
  <link rel="stylesheet" href="/csai-network.css">
{ld}{brand}</head>
<body>
  <a class="skip-link" href="#main">Skip to content</a>
  <header class="site-header">
    <div class="container header-row">
      <a class="csai-lockup csai-lockup--dark" href="/" aria-label="{e(site['topic'])} home"><img src="/brand/csai-logo-reversed.svg" alt="CloudSchool.ai" width="148" height="30"><span class="csai-lockup__topic">{e(site['topic'])}</span></a>
      <nav class="site-nav" aria-label="Main">{nav}<a class="nav-up" href="{e(parent['url'])}">{e(parent['short'])} ↑</a></nav>
      <button class="theme-toggle" type="button" aria-label="Switch light or dark theme" title="Switch light or dark theme"><span aria-hidden="true">◐</span></button>
    </div>
  </header>
  {crumb_html}
  <main id="main">
{body}
  </main>
  <footer class="site-footer">
    <div class="container">
      <p><strong>{e(site['name'])}</strong> · part of the <a href="https://sitemap.cloudschool.ai/">CloudSchool network</a>. Free to read, no sign-in.</p>
      <p class="muted">Facts that change fast (SDK versions, model names, prices) were checked on {site['checked']}. Always confirm against the official docs linked on each page. Questions or corrections: <a href="https://cloudschool.ai/#contact" data-csai-mail="help" aria-label="help at cloudschool dot ai">help [at] cloudschool [dot] ai</a>.</p>
    </div>
  </footer>
{net}{extra}  <script src="/copy-for-llm.js" defer></script>
</body>
</html>
"""


def snippet(fname, caption):
    code = read(os.path.join(PUB, "snippets", fname)).rstrip("\n")
    return (f'<div class="snippet"><div class="snippet-head"><p><strong>{e(caption)}</strong><br><code>{e(fname)}</code></p>'
            f'<a class="button button-secondary" href="/snippets/{e(fname)}" download aria-label="Download {e(fname)}">Download</a></div>'
            f'<pre tabindex="0"><code>{e(code)}</code></pre></div>')


def ext(link):
    return f'<a href="{e(link[1])}" rel="noopener">{e(link[0])}</a>'


def category_body(cat, prev_c, next_c):
    langs = "".join(
        f'<h2 id="{e(l["id"])}">{e(l["name"])}</h2><p>{e(l["text"])}</p>'
        + "".join(snippet(*f) for f in l["files"])
        + f'<p>Official docs: {ext(l["docs"])}. Related: {ext(l["more"])}.</p>' for l in cat["languages"])
    toc = "".join(f'<li><a href="#{e(l["id"])}">{e(l["name"])}</a></li>' for l in cat["languages"])
    left = (f'<a class="button button-secondary" href="/{prev_c["slug"]}/">← {e(prev_c["title"])}</a>' if prev_c
            else '<a class="button button-secondary" href="/">← Home</a>')
    right = (f'<a class="button button-primary" href="/{next_c["slug"]}/">{e(next_c["title"])} →</a>' if next_c
             else '<a class="button button-primary" href="/academy/">Open the academy →</a>')
    return f"""<section class="section lesson"><div class="container lesson-grid">
<aside class="toc" aria-label="On this page"><p class="toc-h">On this page</p><ol>{toc}</ol></aside>
<article class="prose">
<p class="eyebrow">Languages</p>
<h1>{e(cat['title'])}</h1>
<p class="lead">{e(cat['summary'])}</p>
<p>{e(cat['why'])}</p>
{langs}
<nav class="lesson-nav" aria-label="Categories">{left}{right}</nav>
</article>
</div></section>"""


def write_zip(names):
    """All snippets in one zip, with fixed timestamps so that a rebuild gives the same file."""
    with zipfile.ZipFile(os.path.join(PUB, "snippets", "code-snippets.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for n in names:
            info = zipfile.ZipInfo(n, (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, read(os.path.join(PUB, "snippets", n)))


def main():
    site = json.loads(read(os.path.join(DATA, "site.json")))
    brand, net = existing_blocks()
    lessons = load_lessons()
    dom = site["domain"]
    provider = {"@type": "Organization", "name": "CloudSchool.ai", "url": "https://cloudschool.ai"}
    urls = []
    old_map = os.path.join(PUB, "sitemap.xml")
    lastmod = dict(re.findall(r"<loc>https://[^/]+(/[^<]*)</loc>\s*<lastmod>([^<]+)", read(old_map))) if os.path.exists(old_map) else {}

    def publish(path, text):
        """Write one page and list it in the sitemap. An unchanged page keeps its date."""
        if write(os.path.join(PUB, *path.strip("/").split("/"), "index.html"), text) or path not in lastmod:
            lastmod[path] = TODAY.isoformat()
        urls.append(path)

    gh = json.loads(read(os.path.join(DATA, "github.json")))
    gh_file = os.path.join(DATA, "github-repos.json")
    saved = json.loads(read(gh_file)) if os.path.exists(gh_file) else []
    if "--refresh-github" in sys.argv[1:]:
        saved = github_index.refresh(gh, saved)
        write(gh_file, json.dumps(saved, indent=1, ensure_ascii=False) + "\n")
    repos = github_index.load(gh, saved)
    n_files = sum(len(r["files"]) for r in repos)

    def card(i, l):
        return (f'<a class="card lesson-card" href="/academy/{l["slug"]}/"><span class="num">{i:02d}</span>'
                f'<h3>{e(l["title"])}</h3><p>{e(l["summary"])}</p><span class="meta">{l["minutes"]} min read</span></a>')

    cards = '<div class="grid cards">' + "".join(card(i + 1, l) for i, l in enumerate(lessons)) + "</div>"

    # Home
    cats = site["categories"]
    names = sorted({f[0] for c in cats for l in c["languages"] for f in l["files"]})
    write_zip(names)
    cat_cards = "".join(
        f'<div class="card"><h3><a href="/{c["slug"]}/">{e(c["title"])}</a></h3><p>{e(c["summary"])}</p><ul class="langs">'
        + "".join(f'<li><a href="/{c["slug"]}/#{e(l["id"])}">{e(l["name"])}</a></li>' for l in c["languages"])
        + "</ul></div>" for c in cats)
    home_body = f"""<section class="hero"><div class="container">
<p class="eyebrow">Code · free</p>
<h1>Read it, run it, change it: a practical start with code</h1>
<p class="lead">AI can write code for you. You still need to read it, judge it and run it safely. This site shows the main kinds of languages, with small examples you can download, and explains how code is written, built and reviewed.</p>
<div class="hero-actions"><a class="button button-primary" href="#languages">Browse the languages</a><a class="button button-secondary" href="/snippets/code-snippets.zip" download>Download all {len(names)} snippets (zip)</a></div>
</div></section>
<section class="section"><div class="container">
<h2 id="languages">Four kinds of languages</h2>
<div class="grid cards">{cat_cards}</div>
<p class="muted">The groups overlap in real life. Python is both a scripting and an imperative language, and JavaScript started as a scripting language.</p>
</div></section>
<section class="section section-alt"><div class="container">
<h2 id="academy">How code is written, built and reviewed</h2>
{cards}
</div></section>
<section class="section"><div class="container">
<h2 id="github">Longer scripts, labs and AI skills on GitHub</h2>
<p>The snippets here are short on purpose. Our public GitHub repositories hold the rest: PowerShell for Windows Server, SQL Server queries, templates for Bicep and Terraform, and the labs, cheatsheets and AI skills from our courses. {n_files} files, in one searchable list.</p>
<p class="actions"><a class="button button-secondary" href="/github/">Search our GitHub files</a></p>
<h2 id="safely">Run snippets safely</h2>
<p>Read a script before you run it, and try it on a test machine first. The Bicep, ARM and Terraform examples create a real storage account that may cost a little, so delete it when you finish.</p>
</div></section>"""
    course = {
        "@context": "https://schema.org", "@type": "Course", "name": site["course_name"],
        "url": f"https://{dom}/", "description": site["description"], "provider": provider,
        "isAccessibleForFree": True, "inLanguage": "en",
        "isPartOf": {"@type": "WebSite", "name": "CloudSchool.ai", "url": "https://cloudschool.ai"},
        "about": site["keywords"],
        "hasCourseInstance": {"@type": "CourseInstance", "courseMode": "online", "courseWorkload": "PT%dM" % sum(l["minutes"] for l in lessons)},
    }
    publish("/", page(site, brand, net, title=site["title"], desc=site["description"],
          path="/", crumbs=None, body=home_body, jsonld=course))

    # Language categories
    for i, c in enumerate(cats):
        ld = {"@context": "https://schema.org", "@type": "ItemList", "name": c["title"],
              "itemListElement": [{"@type": "ListItem", "position": n, "name": l["name"], "url": f"https://{dom}/{c['slug']}/#{l['id']}"}
                                  for n, l in enumerate(c["languages"], 1)]}
        publish(f"/{c['slug']}/", page(site, brand, net,
              title=f"{c['title']}: {', '.join(l['name'] for l in c['languages'])} | CloudSchool.ai", desc=c["summary"],
              path=f"/{c['slug']}/", crumbs=[(site["topic"], "/"), (c["title"], None)],
              body=category_body(c, cats[i - 1] if i else None, cats[i + 1] if i + 1 < len(cats) else None), jsonld=ld))

    # GitHub section
    publish("/github/", page(site, brand, net, title="CloudSchool on GitHub: scripts, labs and AI skills | CloudSchool.ai",
            desc=gh["description"], path="/github/", crumbs=[(site["topic"], "/"), ("GitHub", None)],
            body=github_index.body(gh, repos), jsonld=github_index.jsonld(gh, repos, f"https://{dom}/github/"),
            script="/assets/js/github.js"))

    # Academy index
    acad_body = f"""<section class="section"><div class="container">
<p class="eyebrow">{e(site['topic'])} Academy</p>
<h1>{e(site['academy_title'])}</h1>
<p class="lead">{e(site['academy_intro'])}</p>
{cards}
<div class="callout"><p><strong>How to use the academy.</strong> Lessons build on each other, so start at 01 if the topic is new to you. Each lesson ends with a short checklist you can apply at work the same day.</p></div>
</div></section>"""
    crumbs_a = [(site["topic"], "/"), ("Academy", None)]
    item_list = {"@context": "https://schema.org", "@type": "ItemList", "name": site["academy_title"],
                 "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": l["title"],
                                      "url": f"https://{dom}/academy/{l['slug']}/"} for i, l in enumerate(lessons)]}
    publish("/academy/", page(site, brand, net,
          title=f"{site['topic']} Academy | {site['name']} | CloudSchool.ai", desc=site["academy_intro"],
          path="/academy/", crumbs=crumbs_a, body=acad_body, jsonld=item_list))

    # Lessons
    for i, l in enumerate(lessons):
        prev_l = lessons[i - 1] if i > 0 else None
        next_l = lessons[i + 1] if i + 1 < len(lessons) else None
        toc = ""
        if l["toc"]:
            toc = '<aside class="toc" aria-label="On this page"><p class="toc-h">On this page</p><ol>' + "".join(
                f'<li><a href="#{e(a)}">{t}</a></li>' for a, t in l["toc"]) + "</ol></aside>"
        nav = '<nav class="lesson-nav" aria-label="Lessons">'
        nav += f'<a class="button button-secondary" href="/academy/{prev_l["slug"]}/">← {e(prev_l["title"])}</a>' if prev_l else '<a class="button button-secondary" href="/academy/">← All lessons</a>'
        nav += f'<a class="button button-primary" href="/academy/{next_l["slug"]}/">{e(next_l["title"])} →</a>' if next_l else '<a class="button button-primary" href="/academy/">Back to the academy →</a>'
        nav += "</nav>"
        body = f"""<section class="section lesson"><div class="container lesson-grid">
{toc}
<article class="prose">
<p class="eyebrow">Lesson {i + 1:02d} · {l['minutes']} min read</p>
<h1>{e(l['title'])}</h1>
<p class="lead">{e(l['summary'])}</p>
{l['body']}
{nav}
</article>
</div></section>"""
        ld = {"@context": "https://schema.org", "@type": "LearningResource", "name": l["title"],
              "description": l["summary"], "url": f"https://{dom}/academy/{l['slug']}/",
              "learningResourceType": "Lesson", "isAccessibleForFree": True, "inLanguage": "en",
              "timeRequired": f"PT{l['minutes']}M", "provider": provider,
              "isPartOf": {"@type": "Course", "name": site["course_name"], "url": f"https://{dom}/"}}
        publish(f"/academy/{l['slug']}/", page(site, brand, net,
              title=f"{l['title']} | {site['topic']} Academy | CloudSchool.ai", desc=l["summary"],
              path=f"/academy/{l['slug']}/", crumbs=[(site["topic"], "/"), ("Academy", "/academy/"), (l["title"], None)],
              body=body, jsonld=ld))

    # 404
    nf = f"""<section class="section notfound"><div class="container">
<p class="eyebrow">404</p><h1>This page does not exist</h1>
<p>Everything on {e(dom)} starts on the home page or in the academy.</p>
<p class="actions"><a class="button button-primary" href="/">Go to the home page</a> <a class="button button-secondary" href="/academy/">Open the academy</a></p>
</div></section>"""
    write(os.path.join(PUB, "404.html"), page(site, brand, net, title=f"Page not found | {site['name']}",
          desc="Page not found.", path="/404.html", crumbs=None, body=nf, noindex=True))

    # SEO / AEO files
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        sm.append(f"  <url><loc>https://{dom}{u}</loc><lastmod>{lastmod[u]}</lastmod></url>")
    sm.append("</urlset>")
    write(os.path.join(PUB, "sitemap.xml"), "\n".join(sm) + "\n")
    llms = [f"# {site['name']} ({dom})", f"> {site['description']}", "",
            "- Directory: [sitemap.cloudschool.ai](https://sitemap.cloudschool.ai)",
            "- Main site: [cloudschool.ai](https://cloudschool.ai)", "", "## Languages"]
    for c in cats:
        llms.append(f"- [{c['title']}](https://{dom}/{c['slug']}/): {c['summary']} ({', '.join(l['name'] for l in c['languages'])})")
    llms += ["", "## Snippets"] + [f"- [{n}](https://{dom}/snippets/{n})" for n in names]
    llms += ["", "## GitHub repositories", f"- [Searchable list of all files](https://{dom}/github/)"]
    llms += [f"- [{r['title']}]({r['url']}): {r['summary']}" for r in repos]
    llms += ["", f"## {site['topic']} Academy"]
    for i, l in enumerate(lessons):
        llms.append(f"- [{i + 1:02d} {l['title']}](https://{dom}/academy/{l['slug']}/): {l['summary']}")
    if site.get("related"):
        llms += ["", "## Related CloudSchool sites"] + [f"- [{r[0]}]({r[1]}): {r[2]}" for r in site["related"]]
    write(os.path.join(PUB, "llms.txt"), "\n".join(llms) + "\n")
    print(f"built {len(urls)} pages for {dom}")
    # Greek pages (/el/) from i18n/el.json. "allow_missing" there: a new repository or file keeps its English text.
    subprocess.run([sys.executable, os.path.join(ROOT, "i18n", "greek.py")], check=True)


if __name__ == "__main__":
    main()
