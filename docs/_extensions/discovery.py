"""Publish search metadata and discovery files with the Sphinx HTML build."""

import json
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree as ET

from bs4 import BeautifulSoup
from sphinx.errors import ExtensionError


PAGES = {
    "index": (
        "Open Source Actuarial Software – Casualty Actuarial Society",
        "Explore open source actuarial software from the Casualty Actuarial Society, "
        "including Python and R tools for loss reserving, insurance data modeling, and research.",
    ),
    "projects": (
        "Open Source Actuarial Projects – CAS",
        "Browse public CAS repositories by project, programming language, and launch date. "
        "Find source code and documentation for actuarial software.",
    ),
    "activities": (
        "Open Source Development Activity – CAS",
        "See how the Casualty Actuarial Society’s open source projects are growing. "
        "Explore contributors, commits, pull requests, and closed issues.",
    ),
    "resources": (
        "Actuarial Programming and Open Source Resources – CAS",
        "Find Python and R tutorials, GitHub guides, and documentation tools for "
        "actuaries who build and maintain open source software.",
    ),
    "about": (
        "Contribute to CAS Open Source Projects",
        "Learn how to join the CAS Open-Source Projects Working Group, contribute "
        "to an existing project, or propose a new actuarial software project.",
    ),
}


def page_url(app, name):
    return app.config.html_baseurl + ("" if name == "index" else app.builder.get_target_uri(name))


def project_catalog(html):
    """Use the published directory snapshot, including during offline builds."""
    projects = []
    table = BeautifulSoup(html, "html.parser")
    for row in table.select("table.cas-repo-table tbody tr"):
        name, description, language, stars, forks, started = row.find_all("td")
        docs = description.select_one("a.cas-docs")
        if docs:
            docs.extract()
        month = started.get_text(strip=True)
        projects.append({
            "name": name.get_text(strip=True),
            "organization": "casact",
            "repository": name.a["href"],
            "documentation": docs["href"] if docs else None,
            "description": description.get_text(strip=True) or None,
            "language": language.get_text(strip=True) or None,
            "topics": row.get("data-topics", "").split(),
            "license": row.get("data-license"),
            "archived": row.get("data-archived") == "true",
            "stars": int(stars.get_text(strip=True)),
            "forks": int(forks.get_text(strip=True)),
            "first_commit_month": datetime.strptime(month, "%Y %b").strftime("%Y-%m") if month else None,
        })
    if not projects:
        raise ExtensionError("No repositories found in the Projects table")
    return projects


def project_list(projects):
    items = []
    for position, project in enumerate(projects, 1):
        item = {"@type": "CreativeWork", "name": project["name"], "url": project["repository"]}
        if project["description"]:
            item["description"] = project["description"]
        # The directory also contains papers, slides and data repositories.
        if project["name"].lower() in {"chainladder-python", "faslr", "pcdm", "tryangle"}:
            item["@type"] = "SoftwareSourceCode"
            item["codeRepository"] = project["repository"]
            if project["language"]:
                item["programmingLanguage"] = project["language"]
            if project["documentation"]:
                item["subjectOf"] = {"@type": "WebPage", "url": project["documentation"]}
        items.append({"@type": "ListItem", "position": position, "item": item})
    return {"@type": "ItemList", "numberOfItems": len(items), "itemListElement": items}


def page_context(app, pagename, templatename, context, doctree):
    if pagename not in PAGES:
        return

    base = app.config.html_baseurl
    url = page_url(app, pagename)
    title, description = PAGES[pagename]
    image = base + "_static/images/favicon.png"
    group = {
        "@type": "Organization",
        "@id": base + "#working-group",
        "name": app.config.project,
        "url": base,
        "sameAs": ["https://github.com/casact"],
        "parentOrganization": {
            "@type": "Organization",
            "name": "Casualty Actuarial Society",
            "url": "https://www.casact.org/",
            "logo": image,
        },
    }
    site = {
        "@type": "WebSite",
        "@id": base + "#website",
        "name": app.config.project,
        "url": base,
        "publisher": {"@id": group["@id"]},
    }
    page = {
        "@type": "WebPage",
        "@id": url + "#webpage",
        "url": url,
        "name": title,
        "description": description,
        "isPartOf": {"@id": site["@id"]},
    }
    if pagename != "index":
        page["breadcrumb"] = {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": base},
                {"@type": "ListItem", "position": 2, "name": context["title"], "item": url},
            ],
        }
    if pagename == "projects":
        page["@type"] = "CollectionPage"
        page["mainEntity"] = project_list(project_catalog(context["body"]))

    # The base theme emits the canonical link from pageurl.
    context.update(
        pageurl=url,
        discovery_base=base,
        discovery_title=title,
        discovery_description=description,
        discovery_image=image,
        discovery_graph={"@context": "https://schema.org", "@graph": [group, site, page]},
    )


def agent_guide(app, homepage, projects):
    base = app.config.html_baseurl
    lines = [
        "# CAS Open Source Projects",
        "",
        "> The Casualty Actuarial Society’s Open-Source Projects Working Group supports "
        "open source software and research for property and casualty actuaries.",
        "",
        "## Project directory",
        "",
        f"- [Public project catalog]({base}projects.json) — Repository and documentation URLs, "
        "descriptions, languages, topics, licenses and GitHub statistics.",
        f"- [All projects]({page_url(app, 'projects')})",
        "- [CAS on GitHub](https://github.com/casact)",
        "",
        "## Featured projects",
        "",
    ]
    descriptions = {p["name"].lower(): p["description"] for p in projects}
    for card in BeautifulSoup(homepage, "html.parser").select(".sd-card"):
        link = card.select_one("a.sd-stretched-link")
        title = card.select_one(".sd-card-title")
        if link and title:
            name = title.get_text(strip=True)
            description = descriptions.get(name.lower())
            line = f"- [{name}]({link['href']})"
            if description:
                line += " — " + " ".join(description.split())
            lines.append(line)
    lines.extend([
        "",
        "## Working group",
        "",
        f"- [Home]({base})",
        f"- [Development activity]({page_url(app, 'activities')})",
        f"- [Programming resources]({page_url(app, 'resources')})",
        f"- [Join and contribute]({page_url(app, 'about')})",
    ])
    return "\n".join(lines) + "\n"


def publish(app, exception):
    if exception or app.builder.name != "html":
        return

    out = Path(app.outdir)
    base = app.config.html_baseurl
    sitemap = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    # PCDM publishes its own documentation at a separate Pages project path.
    urls = [page_url(app, name) for name in PAGES] + [base + "pcdm/"]
    for url in urls:
        ET.SubElement(ET.SubElement(sitemap, "url"), "loc").text = url
    ET.indent(sitemap)
    ET.ElementTree(sitemap).write(out / "sitemap.xml", encoding="utf-8", xml_declaration=True)
    (out / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\n\nSitemap: {base}sitemap.xml\n", encoding="utf-8"
    )
    projects = project_catalog((out / "projects.html").read_text(encoding="utf-8"))
    (out / "projects.json").write_text(
        json.dumps(projects, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    homepage = (out / "index.html").read_text(encoding="utf-8")
    (out / "llms.txt").write_text(agent_guide(app, homepage, projects), encoding="utf-8")


def setup(app):
    app.connect("html-page-context", page_context)
    app.connect("build-finished", publish)
    return {"parallel_read_safe": True, "parallel_write_safe": True}
