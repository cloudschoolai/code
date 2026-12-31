<!-- CSAI-BRAND-LOGO -->
<p>
  <a href="https://cloudschool.ai"><picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://brand.cloudschool.ai/logos/png/csai-full-reversed.png">
    <img alt="CloudSchool.ai" src="https://brand.cloudschool.ai/logos/png/csai-full-color.png" width="280">
  </picture></a>
</p>

# code
CloudSchool Code Snippets


This repository holds two things:

- **code.cloudschool.ai**, the website: https://code.cloudschool.ai
- **Longer scripts and templates** in `bash/`, `csharp/`, `iac/`, `powershell/`, `python/` and `sql/`

## Website

Static site, no backend. Only `public/` is served.

```
site/site.json            SEO text, navigation, the four language categories
site/lessons/NN-slug.html academy lessons (first line is a JSON comment)
site/github.json          titles and descriptions for the /github/ section (public repositories)
site/github-repos.json    the repositories and files as GitHub lists them, written by --refresh-github
public/snippets/          the downloadable files, shown on the category pages
scripts/build.py          writes public/: pages, 404, sitemap.xml, llms.txt and the snippets zip
```

The GitHub section updates itself on every deploy: new public repositories appear, archived and removed ones go.
Names in `skip_repos` or starting with a `skip_prefixes` entry in `site/github.json` never appear.
Files without an entry in `site/github.json` show their file name as title. To update the saved list by hand, run
`python3 scripts/build.py --refresh-github`. It never signs in to GitHub, so it can't see private repositories.

Edit, then run `python3 scripts/build.py` and commit `public/` too. The network bar, `public/brand/` and the
CSAI-BRAND block come from cloudschoolai/sitemap `network/build.py`.
Deployed on push to main by Cloudflare Workers Builds (`npx wrangler deploy`).
- Greek version (`/el/`): the Greek texts are in `i18n/el.json` (English text to Greek text). The build runs `i18n/greek.py`, writes `public/el/` and stops when an English text has no Greek. Technical terms stay in English. Master copy of the script: `network/greek.py` in `cloudschoolai/sitemap`.
