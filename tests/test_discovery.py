"""Verify discovery artifacts in the deployment build or a fresh offline build."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

from bs4 import BeautifulSoup


ROOT = Path(__file__).resolve().parents[1]
BASE = "https://casact.github.io/"
PAGES = ("index", "projects", "activities", "resources", "about")


class DiscoveryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if "DISCOVERY_HTML" in os.environ:
            cls.out = Path(os.environ["DISCOVERY_HTML"])
        else:
            tmp = tempfile.TemporaryDirectory()
            cls.addClassCleanup(tmp.cleanup)
            cls.out = Path(tmp.name)
            subprocess.run(
                [sys.executable, "-m", "sphinx", "-q", "-W", "-b", "html", "docs", str(cls.out)],
                cwd=ROOT, check=True,
            )

    def page(self, name):
        return BeautifulSoup((self.out / f"{name}.html").read_text(encoding="utf-8"), "html.parser")

    def test_google_verification(self):
        tags = self.page("index").head.select('meta[name="google-site-verification"]')
        self.assertTrue(any(tag.get("content", "").strip() for tag in tags))

    def test_pages_and_sitemap(self):
        urls, titles, descriptions = set(), set(), set()
        for name in PAGES:
            with self.subTest(name=name):
                page = self.page(name)
                url = BASE if name == "index" else f"{BASE}{name}.html"
                urls.add(url)
                self.assertEqual([a["href"] for a in page.select('link[rel="canonical"]')], [url])
                self.assertFalse(page.select('meta[name="robots"][content*="noindex"]'))
                self.assertEqual(page.select_one('link[rel="help"]')["href"], BASE + "llms.txt")
                title = page.title.get_text(strip=True)
                description = page.select_one('meta[name="description"]')["content"]
                self.assertTrue(title and description)
                titles.add(title)
                descriptions.add(description)
                for key, value in [("title", title), ("description", description), ("url", url)]:
                    self.assertEqual(page.select_one(f'meta[property="og:{key}"]')["content"], value)
                image = page.select_one('meta[property="og:image"]')["content"]
                self.assertTrue(image.startswith(BASE) and (self.out / image[len(BASE):]).is_file())
                graph = json.loads(page.select_one('script[type="application/ld+json"]').string)
                self.assertEqual(graph["@context"], "https://schema.org")
                nodes = {node["@id"]: node for node in graph["@graph"]}
                article = nodes[url + "#webpage"]
                self.assertEqual(article["url"], url)
                site = nodes[article["isPartOf"]["@id"]]
                self.assertEqual(site["@type"], "WebSite")
                self.assertEqual(nodes[site["publisher"]["@id"]]["@type"], "Organization")
                if name != "index":
                    crumbs = article["breadcrumb"]["itemListElement"]
                    self.assertEqual([crumb["item"] for crumb in crumbs], [BASE, url])
        self.assertEqual(len(titles), len(PAGES))
        self.assertEqual(len(descriptions), len(PAGES))
        locations = ET.parse(self.out / "sitemap.xml").findall(
            ".//{http://www.sitemaps.org/schemas/sitemap/0.9}loc"
        )
        self.assertCountEqual([loc.text for loc in locations], urls | {BASE + "pcdm/"})
        for name in ("search", "genindex"):
            self.assertIn("noindex", self.page(name).select_one('meta[name="robots"]')["content"])

    def test_crawlers_and_agent_links(self):
        robots = (self.out / "robots.txt").read_text(encoding="utf-8")
        self.assertIn("User-agent: *\nAllow: /", robots)
        self.assertIn("Sitemap: " + BASE + "sitemap.xml", robots)
        guide = (self.out / "llms.txt").read_text(encoding="utf-8")
        self.assertTrue(guide.startswith("# "))
        for path in ("", "projects.json", "projects.html", "activities.html", "about.html", "resources.html"):
            self.assertIn(f"]({BASE}{path})", guide)
        cards = self.page("index").select(".sd-card a.sd-stretched-link")
        self.assertTrue(cards)
        for card in cards:
            self.assertIn(f"]({card['href']})", guide)

    def test_catalog_matches_page_and_structured_list(self):
        page = self.page("projects")
        self.assertTrue(page.select_one('a[href="projects.json"]'))
        self.assertEqual(page.select_one('link[type="application/json"]')["href"], BASE + "projects.json")
        projects = json.loads((self.out / "projects.json").read_text(encoding="utf-8"))
        links = page.select("td.cas-repo-name a")
        self.assertTrue(links)
        self.assertEqual([p["repository"] for p in projects], [link["href"] for link in links])
        self.assertEqual(len({p["name"].lower() for p in projects}), len(links))
        graph = json.loads(page.select_one('script[type="application/ld+json"]').string)["@graph"]
        listing = next(node for node in graph if node["@type"] == "CollectionPage")["mainEntity"]
        self.assertEqual(listing["numberOfItems"], len(projects))
        self.assertEqual(len(listing["itemListElement"]), len(projects))
        for i, (project, entry) in enumerate(zip(projects, listing["itemListElement"]), 1):
            self.assertEqual(entry["position"], i)
            self.assertEqual(entry["item"]["url"], project["repository"])
            self.assertEqual(entry["item"]["name"], project["name"])
            self.assertEqual(project["repository"].lower(), f"https://github.com/casact/{project['name']}".lower())
            if project["documentation"]:
                self.assertTrue(page.find("a", href=project["documentation"]))
