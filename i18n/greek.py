#!/usr/bin/env python3
"""Greek version of a static CloudSchool site, made from its finished English pages.

Usage:  python3 greek.py [repo folder]            (default: the folder above this file)
        python3 greek.py [repo folder] --list     (print every text that has no Greek yet)

Reads the English pages in public/ (or in the repo root when there is no public/) and i18n/el.json:
  {"site": "https://name.cloudschool.ai", "allow_missing": false, "text": {"English text": "Greek text"}}
Writes el/<same path> for every page, and adds to both versions the EN/EL switch and hreflang links,
a Greek block to llms.txt and the Greek addresses to sitemap.xml. It can run again at any time: it replaces what it wrote before.

A text is one paragraph, heading, cell or label. Tags inside it are numbered: "Read <1>the guide</1> first".
In the Greek text <1/> repeats a whole element unchanged, which suits code and product names.
Text without Greek stops the build, so an English change can't leave a stale Greek page. With
"allow_missing" (sites whose data changes by itself) it stays in English and is only reported.
"patterns" (optional) holds sentences whose names, numbers and dates change by themselves:
{"regular expression for the whole English text": "Greek text with \\1, \\2 for its groups"}.
Dates such as 24 Dec 2026 in them get the Greek month.
"root" (optional) is the folder with the finished pages, for sites that are built at deploy time (Astro: "dist").
Those take the network bar of the Greek pages from i18n/network-el.html, which network/build.py writes.

The master copy is network/greek.py in github.com/cloudschoolai/sitemap. The network bar of the Greek
pages comes from network/build.py there.
"""
import html
import json
import os
import re
import sys

DATE = re.compile(r"\b(\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) (\d{4})\b")
MONTHS = dict(zip("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(),
                  "Ιαν Φεβ Μαρ Απρ Μαΐ Ιουν Ιουλ Αυγ Σεπ Οκτ Νοε Δεκ".split()))
# Sites whose pages have the same path under /el/: Greek pages link to the Greek page there.
GREEK_SITES = ("gateway", "rag", "llm", "agents", "edge", "courses", "books", "aifundamentals",
               "backup", "robotics", "sme", "language", "ai-datacenter", "disasters", "blueteam", "redteam", "cloud-native", "ai-native", "quantum", "cybersecurity", "responsible", "move", "migrate", "models", "certifications", "scripts", "developers", "iac-azure",
               "cloud", "iac", "ai", "infrastructure", "dev", "academy",
               "compute", "storage", "networking", "os", "windows", "linux", "ad", "gpo", "blockchain", "ml", "updates", "deepweb", "skill-editor", "mcp", "code", "prompts", "employees", "learn",
               "labs", "magazine", "registry", "sitemap", "glossary", "feedback", "skills", "videos")
GREEK_HOME = ("blog", "mobile")  # only the home page has a Greek version
INLINE = {"a", "strong", "em", "b", "i", "code", "span", "kbd", "small", "sup", "sub", "abbr", "mark", "u", "s",
          "br", "img", "wbr", "svg", "time", "q", "cite", "var", "samp"}
VOID = {"br", "img", "wbr"}
SKIP_DIRS = {".git", "node_modules", ".wrangler", "brand", "assets", "el", "src", "i18n"}
SKIP_TOP = {"assist", "email", "gsc", "health", "network"}  # folders of the sitemap repo, skipped only at the top level
NET = re.compile(r"<!-- CSAI-NETWORK:START.*?<!-- CSAI-NETWORK:END -->", re.S)
BRAND = re.compile(r"<!-- CSAI-BRAND:START.*?<!-- CSAI-BRAND:END -->", re.S)
SWITCH = re.compile(r"<!-- CSAI-LANG:START -->.*?<!-- CSAI-LANG:END -->", re.S)
HREFLANG = re.compile(r'\n[ \t]*<link rel="alternate" hreflang="[^>]*>')
CANONICAL = re.compile(r'([ \t]*)<link rel="canonical" href="([^"]+)">')
# Where the EN/EL switch goes: after the first of these that the page has.
SWITCH_AFTER = (re.compile(r'<div class="nav-tools[^"]*">'),
                re.compile(r'<a class="nav-academy"[^>]*>[^<]*</a>'),
                re.compile(r'<header.*?<a href="(?:/el)?/academy/?"[^>]*>[^<]*</a>', re.S),
                re.compile(r'<nav\b(?:(?!</nav>).)*?<a href="(?:/el)?/academy/?"[^>]*>[^<]*</a>', re.S))
TOKEN = re.compile(r"<!--.*?-->|<(script|style|pre|textarea|svg)\b.*?</\1>|<[^>]+>|[^<]+", re.S)
LETTERS = re.compile(r"[A-Za-z]")
ATTR = re.compile(r'(\s(?:aria-label|title|alt|placeholder|data-label)=")([^"]*)(")')
META = re.compile(r'<meta (?:name|property)="(?:description|og:title|og:description|twitter:title|twitter:description)"')


class Site:
    def __init__(self, repo):
        self.repo = repo
        cfg = json.load(open(os.path.join(repo, "i18n", "el.json"), encoding="utf-8"))
        public = os.path.join(repo, "public")
        self.root = os.path.join(repo, cfg["root"]) if "root" in cfg else public if os.path.isdir(public) else repo
        bar = os.path.join(repo, "i18n", "network-el.html")
        self.bar = open(bar, encoding="utf-8").read() if os.path.exists(bar) else ""
        self.base, self.text, self.allow = cfg["site"], cfg["text"], cfg.get("allow_missing", False)
        self.patterns = [(re.compile(k), v) for k, v in cfg.get("patterns", {}).items()]
        self.missing, self.used = {}, set()
        self.files = sorted(self.find())
        self.paths = {self.address(f) for f in self.files}

    def find(self):
        for dp, dns, fns in os.walk(self.root):
            dns[:] = [d for d in dns if d not in SKIP_DIRS and not d.startswith(".")
                      and not (dp == self.root and d in SKIP_TOP)]
            for f in fns:
                p = os.path.join(dp, f)
                if f.endswith(".html") and not re.match(r"google[0-9a-f]+\.html$", f) \
                        and 'http-equiv="refresh"' not in open(p, encoding="utf-8").read():
                    yield os.path.relpath(p, self.root).replace(os.sep, "/")

    @staticmethod
    def address(f):
        """Path of a page without a trailing slash: index.html is "", academy/index.html and academy.html are "/academy"."""
        return re.sub(r"(^|/)index$", "", "/" + f[:-5]).rstrip("/")

    # ---- text ----
    def tr(self, key, page):
        """Greek for a text; parts around " | " and " · " are looked up one by one."""
        if key in self.text:
            self.used.add(key)
            return self.text[key]
        for rx, greek in self.patterns:
            m = rx.fullmatch(key)
            if m:
                return DATE.sub(lambda d: f"{d[1]} {MONTHS[d[2]]} {d[3]}", m.expand(greek))
        if not LETTERS.search(re.sub(r"</?\d+/?>", "", key)):
            return key
        for sep in (" | ", " · "):
            if sep in key and "<" not in key:
                return sep.join(self.tr(k, page) for k in key.split(sep))
        self.missing.setdefault(key, page)
        return key

    def attr(self, value, page):
        return html.escape(self.tr(" ".join(html.unescape(value).split()), page), quote=True)

    def segment(self, nodes, page):
        """Translate one run of text and inline tags."""
        has = lambda n: bool(LETTERS.search(n if isinstance(n, str) else plain(n)))
        if not any(isinstance(n, str) and LETTERS.search(n) for n in nodes):
            return "".join(n if isinstance(n, str) else
                           n[1] + (raw(n[2]) if n[0] in ("code", "svg") else self.segment(n[2], page)) + n[3] for n in nodes)
        i, j = 0, len(nodes)
        while not has(nodes[i]):
            i += 1
        while not has(nodes[j - 1]):
            j -= 1
        els = []

        def key_of(ns):
            out = ""
            for n in ns:
                if isinstance(n, str):
                    out += n
                else:
                    els.append(n)
                    k = len(els)
                    out += f"<{k}/>" if not n[2] else f"<{k}>{key_of(n[2])}</{k}>"
            return out
        src = key_of(nodes[i:j])
        lead, tail = src[:len(src) - len(src.lstrip())], src[len(src.rstrip()):]
        key = " ".join(re.sub(r"&(?!lt;|gt;)[#\w]+;", lambda m: html.unescape(m.group()), src).split())
        out = re.sub(r"&(?!lt;|gt;)", "&amp;", self.tr(key, page))
        for k, n in enumerate(els, 1):
            out = out.replace(f"<{k}/>", raw([n]))
            out = out.replace(f"<{k}>", n[1]).replace(f"</{k}>", n[3])
        return raw(nodes[:i]) + lead + out + tail + raw(nodes[j:])

    def body(self, src, page):
        out, run = [], []

        def flush():
            if run:
                for part in split(run):
                    out.append(part if isinstance(part, str) else self.segment(part, page))
                run.clear()
        for m in TOKEN.finditer(src):
            t = m.group()
            name = re.match(r"</?([a-zA-Z0-9]+)", t)
            name = name.group(1).lower() if name else ""
            if not t.startswith("<") or name in INLINE:
                run.append(t)
            else:
                flush()
                out.append(self.ld(t, page) if name == "script" and "application/ld+json" in t[:60] else t)
        flush()
        return "".join(out)

    def ld(self, tag, page):
        m = re.match(r"(<script[^>]*>)(.*)(</script>)", tag, re.S)
        orgs = {"Organization", "EducationalOrganization", "Person", "Brand"}

        def walk(v, k=None, skip=False):
            if isinstance(v, dict):
                kinds = v.get("@type") or []
                org = bool(orgs & set([kinds] if isinstance(kinds, str) else kinds))
                return {a: walk(b, a, org) for a, b in v.items()}
            if isinstance(v, list):
                return [walk(x, k, skip) for x in v]
            if not isinstance(v, str):
                return v
            if k == "inLanguage":
                return "el"
            if v.startswith(self.base):
                return self.link(v)
            if k in ("name", "headline", "description", "text", "alternativeHeadline") and not skip:
                return self.tr(" ".join(html.unescape(v).split()), page)
            return v
        return m.group(1) + json.dumps(walk(json.loads(m.group(2))), ensure_ascii=False).replace("</", "<\\/") + m.group(3)

    # ---- links ----
    def link(self, u):
        own = u.startswith(self.base) and u[len(self.base):][:1] in ("", "/", "#")
        path = u[len(self.base):] if own else u
        if own or re.match(r"/(?!/)", u):
            p, rest = re.match(r"([^?#]*)(.*)", path, re.S).groups()
            if p.rstrip("/") in self.paths:
                return (self.base if own else "") + "/el" + (p or "/") + rest
            return u
        m = re.match(r"https://([a-z-]+)\.cloudschool\.ai(/[^?#]*)?(.*)$", u, re.S)
        if m and m.group(1) in GREEK_HOME and (m.group(2) or "/") == "/":
            return f"https://{m.group(1)}.cloudschool.ai/el/{m.group(3)}"
        if m and m.group(1) in GREEK_SITES and not (m.group(2) or "/").startswith("/el/") and "." not in (m.group(2) or ""):
            return f"https://{m.group(1)}.cloudschool.ai/el{m.group(2) or '/'}{m.group(3)}"
        return u

    # ---- pages ----
    def switch(self, page, lang):
        a = self.address(page)
        ends_slash = page.endswith("index.html")
        en = "/" if page in ("index.html", "404.html") else a + ("/" if ends_slash else "")
        other = ('<span aria-current="true">EN</span>' f'<a href="/el{en}" hreflang="el" lang="el" title="Ελληνικά">EL</a>') if lang == "en" \
            else (f'<a href="{en}" hreflang="en" lang="en" title="English">EN</a>' '<span aria-current="true">EL</span>')
        label = "Language" if lang == "en" else "Γλώσσα"
        return f'<!-- CSAI-LANG:START --><div class="csai-lang" role="group" aria-label="{label}">{other}</div><!-- CSAI-LANG:END -->'

    def dress(self, src, page, lang):
        """Add the language switch and hreflang links to a page."""
        for rx in SWITCH_AFTER:
            m = rx.search(src)
            if m:
                src = src[:m.end()] + self.switch(page, lang) + src[m.end():]
                break
        else:
            if page != "404.html":  # some sites have a plain 404 page without a header
                sys.exit(f"{page}: no place for the EN/EL switch")

        def alternates(m):
            en = m.group(2).replace(self.base + "/el", self.base, 1)
            en = en if en != self.base else en + "/"
            el = self.base + "/el" + en[len(self.base):]
            return m.group(0) + "".join(f'\n{m.group(1)}<link rel="alternate" hreflang="{h}" href="{u}">'
                                        for h, u in (("en", en), ("el", el), ("x-default", en)))
        return src if page == "404.html" else CANONICAL.sub(alternates, src, count=1)

    def page(self, f):
        path = os.path.join(self.root, f)
        old = open(path, encoding="utf-8").read()
        en = HREFLANG.sub("", SWITCH.sub("", old))
        dest = os.path.join(self.root, "el", f)
        keep = [m.group() for rx in (NET, BRAND) for m in [rx.search(en)] if m]
        body = en
        for i, k in enumerate(keep):
            body = body.replace(k, f"<!--KEEP{i}-->")
        body = self.body(body, f)

        def tag(m):
            t = m.group()
            if META.match(t):
                t = re.sub(r'(content=")([^"]*)(")', lambda q: q.group(1) + self.attr(q.group(2), f) + q.group(3), t)
            elif 'property="og:url"' in t or 'name="twitter:url"' in t:
                t = re.sub(r'(content=")([^"]*)(")', lambda q: q.group(1) + self.link(q.group(2)) + q.group(3), t)
            t = ATTR.sub(lambda q: q.group(1) + self.attr(q.group(2), f) + q.group(3), t)
            return re.sub(r'(\s(?:href|action)=")([^"]*)(")', lambda q: q.group(1) + html.escape(self.link(html.unescape(q.group(2)))) + q.group(3), t)
        body = re.sub(r"<(?!!--|script|/)[^>]+>", tag, body)
        body = body.replace('<html lang="en"', '<html lang="el"', 1).replace('content="en_US"', 'content="el_GR"')
        prev = open(dest, encoding="utf-8").read() if os.path.exists(dest) else ""
        prev = self.bar or prev
        for i, k in enumerate(keep):
            rx = NET if "CSAI-NETWORK" in k[:30] else BRAND
            m = rx.search(prev)
            body = body.replace(f"<!--KEEP{i}-->", m.group() if m and rx is NET else k)
        return path, old, self.dress(en, f, "en"), dest, self.dress(body, f, "el")

    def llms(self, pages):
        p = os.path.join(self.root, "llms.txt")
        if not os.path.exists(p):
            return
        txt = re.sub(r"\n+## Ελληνικά\n.*?(?=\n## |\Z)", "", open(p, encoding="utf-8").read(), flags=re.S).rstrip("\n")
        lines = []
        for f, src in pages:
            if f == "404.html":
                continue
            t = html.unescape(re.search(r"<title>(.*?)</title>", src, re.S).group(1)).strip()
            d = re.search(r'<meta name="description" content="([^"]*)"', src)
            u = CANONICAL.search(src)
            lines.append((u.group(2).count("/"), u.group(2), f"- [{t}]({u.group(2)})" + (": " + html.unescape(d.group(1)) if d else "")))
        write(p, txt + "\n\n## Ελληνικά\n" + "\n".join(x[2] for x in sorted(lines)) + "\n")

    def sitemap(self):
        """Both languages of every page in sitemap.xml, each with its alternatives."""
        p = os.path.join(self.root, "sitemap.xml")
        if not os.path.exists(p):
            return
        old = open(p, encoding="utf-8").read()
        if "<urlset" not in old:
            return
        english, greek = [], []
        for loc, rest in re.findall(r"<url>\s*<loc>([^<]+)</loc>(.*?)</url>", old, re.S):
            path = loc[len(self.base):]
            if not loc.startswith(self.base) or path.startswith("/el/") or path == "/el":
                continue
            rest = "".join(f"\n    {m.group()}" for m in re.finditer(r"<(\w+)>[^<]*</\1>", rest))
            if path.rstrip("/") not in self.paths:
                english.append(f"  <url>\n    <loc>{loc}</loc>{rest}\n  </url>")
                continue
            el = f"{self.base}/el{path or '/'}"
            alt = "".join(f'\n    <xhtml:link rel="alternate" hreflang="{h}" href="{u}"/>'
                          for h, u in (("en", loc), ("el", el), ("x-default", loc)))
            english.append(f"  <url>\n    <loc>{loc}</loc>{rest}{alt}\n  </url>")
            greek.append(f"  <url>\n    <loc>{el}</loc>{rest}{alt}\n  </url>")
        head = old[:old.index("<urlset")]
        write(p, head + '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
              + "\n".join(english + greek) + "\n</urlset>\n")

    def run(self, list_only=False):
        done = [self.page(f) for f in self.files]
        if list_only:
            for k in self.missing:
                print(k)
            return
        if self.missing:
            print(f"{len(self.missing)} text(s) without Greek in i18n/el.json:", file=sys.stderr)
            for k, f in list(self.missing.items())[:40]:
                print(f"  {f}: {k[:150]}", file=sys.stderr)
            if not self.allow:
                sys.exit(1)
        for path, old, en, dest, el in done:
            if en != old:
                write(path, en)
            write(dest, el)
        self.llms([(f, d[4]) for f, d in zip(self.files, done)])
        self.sitemap()
        keep = {os.path.normpath(d[3]) for d in done}
        for dp, _, fns in os.walk(os.path.join(self.root, "el")):
            for f in fns:
                if f.endswith(".html") and os.path.normpath(os.path.join(dp, f)) not in keep:
                    os.remove(os.path.join(dp, f))
        unused = len(self.text) - len(self.used)
        print(f"Greek: {len(done)} pages" + (f", {unused} unused text(s) in i18n/el.json" if unused else ""))


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w", encoding="utf-8", newline="\n").write(text)


def raw(nodes):
    return "".join(n if isinstance(n, str) else n[1] + raw(n[2]) + n[3] for n in nodes)


def plain(n):
    return n if isinstance(n, str) else "" if n[0] == "svg" else "".join(plain(c) for c in n[2])


def split(tokens):
    """Tokens of a run to a list of parts: node lists to translate, and unpaired tags as plain strings."""
    names = [(re.match(r"<(/?)([a-zA-Z0-9]+)", t) or [None] * 3) for t in tokens]
    pair, stack = {}, []
    for i, (t, n) in enumerate(zip(tokens, names)):
        if not n[0] or t.startswith("<svg") or n[2].lower() in VOID:
            continue
        if n[1]:
            for s in range(len(stack) - 1, -1, -1):
                if names[stack[s]][2].lower() == n[2].lower():
                    pair[stack[s]] = i
                    del stack[s:]
                    break
        else:
            stack.append(i)
    closes = set(pair.values())

    def nodes(a, b):
        parts, cur, i = [], [], a
        while i < b:
            t, n = tokens[i], names[i]
            if not n[0]:
                cur.append(t)
            elif t.startswith("<svg") or n[2].lower() in VOID:
                cur.append((n[2].lower(), t, [], ""))
            elif i in pair:
                inner = nodes(i + 1, pair[i])
                kids = [x for p in inner for x in (p if isinstance(p, list) else [p])]
                cur.append((n[2].lower(), t, kids, tokens[pair[i]]))
                i = pair[i]
            elif i not in closes:
                parts += [cur, t]
                cur = []
            i += 1
        return [p for p in parts + [cur] if p]
    return nodes(0, len(tokens))


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    Site(os.path.abspath(args[0]) if args else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))).run("--list" in sys.argv)
