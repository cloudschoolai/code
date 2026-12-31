"""The /github/ section: a searchable index of the public repositories of the CloudSchool GitHub account.

site/github.json        hand-written: titles and descriptions, and what to leave out
site/github-repos.json  written by refresh(): the public repositories and their files, as GitHub lists them

refresh() calls the GitHub API without signing in, so it can only ever see public repositories. Never add a
token here: this repository and the page are public. Archived repositories and forks are left out.
If GitHub does not answer, the last saved list stays in use and the build goes on.
"""
import datetime as dt
import html
import json
import os
import re
import urllib.parse
import urllib.request

API = os.environ.get("GITHUB_INDEX_API", "https://api.github.com")  # another address only for tests

KINDS = {
    "ps1": "PowerShell", "psm1": "PowerShell", "psd1": "PowerShell", "py": "Python", "ipynb": "Python",
    "sql": "SQL", "sh": "Bash and containers", "dockerfile": "Bash and containers", "cs": "C#",
    "bicep": "Infrastructure as code", "tf": "Infrastructure as code", "js": "JavaScript", "ts": "JavaScript",
    "md": "Labs and guides", "pdf": "Printable PDF", "csv": "Sample data",
    "json": "Configuration", "yaml": "Configuration", "yml": "Configuration",
}


def e(s):
    return html.escape(s, quote=True)


def get(path):
    req = urllib.request.Request(API + path, headers={
        "Accept": "application/vnd.github+json", "User-Agent": "code-cloudschool-ai-build"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def refresh(cfg, saved):
    """Return the current public repositories, or the saved ones if GitHub can't be read."""
    account, found, page = cfg["account"], [], 1
    try:
        while True:
            batch = get(f"/users/{account}/repos?type=owner&per_page=100&page={page}")
            found += batch
            if len(batch) < 100:
                break
            page += 1
        if not found:
            raise ValueError("GitHub returned no repositories")
        old = {r["name"]: r for r in saved}
        out = []
        for r in found:
            if r["private"] or r["archived"] or r["fork"] or not listed(cfg, r["name"]):
                continue
            item = {"name": r["name"], "description": r["description"] or "", "branch": r["default_branch"],
                    "license": (r["license"] or {}).get("spdx_id") or "", "updated": r["pushed_at"][:10], "files": []}
            try:
                tree = get(f"/repos/{account}/{r['name']}/git/trees/{urllib.parse.quote(r['default_branch'], safe='')}?recursive=1")
                item["files"] = [[t["path"], t["size"]] for t in tree["tree"]
                                 if t["type"] == "blob" and wanted(cfg, r["name"], t["path"], t["size"])]
            except Exception as err:  # an empty repository, or the hourly limit
                print(f"github: no file list for {r['name']} ({err}), using the saved one")
                item["files"] = old.get(r["name"], {}).get("files", [])
            out.append(item)
    except Exception as err:
        print(f"github: could not refresh ({err}), using the saved list")
        return saved
    print(f"github: {len(out)} public repositories")
    return sorted(out, key=lambda r: r["name"].lower())


def listed(cfg, name):
    """False for repositories that stay off the page even while they are public, such as course files."""
    return name not in cfg["skip_repos"] and not name.lower().startswith(tuple(cfg["skip_prefixes"]))


def wanted(cfg, repo, path, size):
    name = path.rsplit("/", 1)[-1]
    if size < cfg["min_bytes"] or name in cfg["skip_names"] or any(p.startswith(".") for p in path.split("/")):
        return False
    return not any(path.startswith(p) for p in cfg["repos"].get(repo, {}).get("skip", []))


def describe(cfg, repo, path):
    """(title, description, kind) of one file. A file nobody has described yet gets its name as title."""
    title, desc, kind = (cfg["files"].get(f"{repo}/{path}", []) + ["", "", ""])[:3]
    parts = path.split("/")
    ext = parts[-1].rsplit(".", 1)[-1].lower()
    if not title:
        stem = parts[-2] if parts[-1] == "SKILL.md" and len(parts) > 1 else parts[-1].rsplit(".", 1)[0]
        title = re.sub(r"[-_]+", " ", stem).strip()
        title = title[:1].upper() + title[1:]
    if not kind:
        kind = KINDS.get(ext, "Other")
        if ext == "md" and (parts[-1] == "SKILL.md" or {"skills", "agents"} & set(parts[:-1])):
            kind = "AI skills and agents"
        elif "iac" in parts[:-1]:
            kind = "Infrastructure as code"
    return title, desc, kind


def load(cfg, repos):
    """Repositories in the order of github.json, new ones last, with everything the page needs."""
    order = list(cfg["repos"])
    out = []
    for r in sorted((r for r in repos if listed(cfg, r["name"])), key=lambda r: (order.index(r["name"]) if r["name"] in order else len(order), r["name"].lower())):
        meta = cfg["repos"].get(r["name"], {})
        url = f"https://github.com/{cfg['account']}/{r['name']}"
        blob = f"{url}/blob/{urllib.parse.quote(r['branch'])}/"
        files = [(*describe(cfg, r["name"], p), p, blob + urllib.parse.quote(p)) for p, s in r["files"]
                 if wanted(cfg, r["name"], p, s)]
        out.append({**r, "title": meta.get("title") or r["name"], "summary": meta.get("summary") or r["description"],
                    "url": url, "zip": f"{url}/archive/refs/heads/{urllib.parse.quote(r['branch'])}.zip",
                    "files": sorted(files, key=lambda f: (f[2], f[0].lower()))})
    return out


def body(cfg, repos):
    total = sum(len(r["files"]) for r in repos)
    kinds = sorted({f[2] for r in repos for f in r["files"]} - {"Other"})
    if any(f[2] == "Other" for r in repos for f in r["files"]):
        kinds.append("Other")
    cards, groups = "", ""
    for r in repos:
        n = len(r["files"])
        day = dt.date.fromisoformat(r["updated"])
        facts = [f"Updated {day.day} {day:%B %Y}"]
        if r["license"] and r["license"] != "NOASSERTION":
            facts.insert(0, f"{r['license']} license")
        browse = (f'<a class="button button-secondary" href="#{e(r["name"])}">See {n} file{"s" if n != 1 else ""}</a>') if n else ""
        cards += (f'<div class="card repo-card"><h3><a href="{e(r["url"])}" rel="noopener">{e(r["title"])}</a></h3>'
                  f'<p class="repo-name"><code>{e(r["name"])}</code></p><p>{e(r["summary"])}</p>'
                  f'<p class="repo-facts">{e(" · ".join(facts))}</p>'
                  f'<p class="repo-links">{browse}<a href="{e(r["zip"])}" aria-label="Download {e(r["name"])} as zip">Download zip</a></p></div>')
        if n:
            items = "".join(
                f'<li data-kind="{e(k)}"><p class="file-title"><a href="{e(u)}" rel="noopener">{e(t)}</a> <span class="kind">{e(k)}</span></p>'
                + (f"<p>{e(d)}</p>" if d else "") + f'<p class="file-path">{e(p)}</p></li>'
                for t, d, k, p, u in r["files"])
            groups += (f'<section class="repo-files" data-repo="{e(r["name"])}"><h3 id="{e(r["name"])}">{e(r["title"])}</h3>'
                       f'<ul class="files">{items}</ul></section>')
    options = "".join(f"<option>{e(k)}</option>" for k in kinds)
    repo_options = "".join(f'<option value="{e(r["name"])}">{e(r["title"])}</option>' for r in repos if r["files"])
    return f"""<section class="section"><div class="container">
<p class="eyebrow">GitHub</p>
<h1>CloudSchool on GitHub</h1>
<p class="lead">You should not have to open every repository to find one script. This page lists what we publish on GitHub, so you can search it all at once and open the file you need.</p>
<h2 id="repositories">Repositories</h2>
<div class="grid cards repo-cards">{cards}</div>
<h2 id="files">Find a file</h2>
<div class="file-search" role="search" hidden>
<label class="grow">Search<input type="search" id="file-q" autocomplete="off" placeholder="For example: permissions, index, template"></label>
<label>Type<select id="file-kind"><option value="">All types</option>{options}</select></label>
<label>Repository<select id="file-repo"><option value="">All repositories</option>{repo_options}</select></label>
</div>
<p class="muted" id="file-count" role="status">{total} files</p>
<p id="file-none" hidden>Nothing matches. Try a shorter word, or <button type="button" class="link-button" id="file-reset">show all files</button>.</p>
{groups}
<div class="callout"><p><strong>Before you run anything.</strong> Read the script first and try it on a test machine. Change sample names, addresses and paths to your own.</p></div>
<p>Everything is also on <a href="https://github.com/{e(cfg['account'])}" rel="noopener">github.com/{e(cfg['account'])}</a>. New to Git? Start with <a href="/academy/code-review-with-git/">Code review with Git and GitHub</a>.</p>
</div></section>"""


def jsonld(cfg, repos, url):
    return {"@context": "https://schema.org", "@type": "CollectionPage", "name": cfg["title"], "url": url,
            "description": cfg["description"], "inLanguage": "en", "isAccessibleForFree": True,
            "mainEntity": {"@type": "ItemList", "itemListElement": [
                {"@type": "ListItem", "position": i, "item": {
                    "@type": "SoftwareSourceCode", "name": r["title"], "description": r["summary"],
                    "codeRepository": r["url"], "dateModified": r["updated"]}} for i, r in enumerate(repos, 1)]}}
