# Search and agent discovery

The Sphinx HTML build generates page titles, descriptions, canonical links,
Open Graph tags and Schema.org JSON-LD. The output directory also contains
four public files.

| File | Contents |
| --- | --- |
| `robots.txt` | Allows crawling across the host and points to the sitemap. |
| `sitemap.xml` | Lists the main public pages and the separately published PCDM homepage. |
| `llms.txt` | Links to the directory, featured projects and working group pages. |
| `projects.json` | Lists public repositories in the same order as the Projects table. |

The catalog uses the GitHub data in the generated Projects table. It includes
repository and documentation URLs, language, description, topics, SPDX license
identifier, archive flag, star and fork counts, and the first commit month.
Missing values are `null` or an empty topic list. A missing license identifier
means GitHub did not supply a recognized SPDX identifier.

Add new public pages to `PAGES` in `docs/_extensions/discovery.py` and the discovery
tests. Maintain project documentation URLs in `HOMEPAGE_CARD_LINKS` in
`scripts/generate_repo_listings.py`.

Pull requests targeting `main` build the site from the checked-in snapshot
and run the full test suite without refreshing live data or deploying.
GitHub Actions refreshes the listings and metrics in the same checkout before
building the site on pushes to `main`, manual runs and daily at 06:00 UTC.
Only the built site is published. The workflow never pushes changes to `main`.
Local Sphinx builds use the checked-in snapshot and work offline once
dependencies are installed.

To reproduce the pull request checks with the locked dependencies, run
these commands from the repository root.

```sh
uv sync --locked --all-extras --python 3.12
uv run --no-sync python -m sphinx -W -b html docs _build/html
DISCOVERY_HTML=_build/html uv run --no-sync python -m unittest discover -s tests -v
```

After deployment, a site owner can verify `https://casact.github.io/` in
[Google Search Console](https://search.google.com/search-console/) and
[Bing Webmaster Tools](https://www.bing.com/webmasters/), submit
`https://casact.github.io/sitemap.xml` and inspect the homepage and Projects page.
