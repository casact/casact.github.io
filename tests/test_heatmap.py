import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from scripts import generate_metrics as metrics


def commit(day, login, name):
    return {
        "sha": "abc123",
        "author": {"login": login} if login else None,
        "commit": {
            "author": {"date": f"{day}T00:00:00Z", "name": name, "email": "omit@example.org"},
            "message": "Fix example\n\nOmit the body",
        },
    }


class HeatmapTest(unittest.TestCase):
    @patch.object(metrics, "fetch_issues_and_pulls")
    @patch.object(metrics, "fetch_commits")
    def test_collect_public_activity(self, fetch_commits, fetch_issues):
        end = date(2026, 1, 1)
        start = metrics.heatmap_start(end)
        repos = [{"name": "one"}, {"name": "two"}, {"name": "secret", "private": True}]
        fetch_commits.side_effect = [
            [
                commit(start - timedelta(days=1), "sam", "Sam"),
                commit(start, None, "Unlinked author"),
                commit(end, "sam", "Sam"),
                commit(end, "actions[bot]", "Actions"),
                commit(end, None, "automation[bot]"),
            ],
            [commit(end, None, "guest@example.org")],
        ]
        issue = {
            "created_at": f"{start}T23:59:59Z",
            "closed_at": f"{end}T00:00:00Z",
            "number": 1,
            "title": "Add example",
            "user": {"login": "sam"},
        }
        fetch_issues.side_effect = [
            [
                issue,
                dict(issue, number=2, closed_at=None),
                dict(issue, number=3, pull_request={}),
                dict(issue, number=4, user={"type": "Bot", "login": "robot"}),
                dict(issue, number=5, user={"login": "actions[bot]"}, pull_request={}),
            ],
            [],
        ]
        commits, pulls, closed, days = metrics.collect_activity(repos, end)
        self.assertEqual(len(commits), 4)
        self.assertEqual(pulls, [("one", start)] * 2)
        self.assertEqual(closed, [("one", end)] * 2)
        self.assertEqual([event["kind"] for event in days[start]], ["commit", "issue", "issue", "pull"])
        self.assertEqual(days[start][0]["name"], "Unlinked author")
        self.assertEqual(days[end][0]["login"], "sam")
        self.assertEqual(len(days[end]), 2)

        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            markup = metrics.write_contributions(days, end, directory)
            self.assertIn("6 contributions in the last year", markup)
            self.assertEqual(markup.count("data-date="), 2)
            # The calendar includes only the visible part of its first month.
            month = directory / f"{start:%Y-%m}.json"
            entries = json.loads(month.read_text(encoding="utf-8"))
            self.assertEqual(entries[str(start)], days[start])
            self.assertIn(str(start - timedelta(days=1)), entries)
            for file in directory.iterdir():
                data = file.read_text(encoding="utf-8")
                self.assertNotIn("@example.org", data)
                self.assertNotIn("Omit the body", data)
                self.assertNotIn("[bot]", data)
            self.assertEqual(ET.parse(directory / "2026.svg").getroot().get("data-total"), "2")

    def test_calendar_year_alignment_and_leap_day(self):
        leap = date(2024, 2, 29)
        svg, total = metrics.build_heatmap_svg(
            {leap: 3, date(2023, 12, 31): 5}, date(2024, 1, 1), date(2024, 12, 31)
        )
        self.assertEqual(total, 3)
        self.assertEqual(svg.count('class="cas-heatmap-cell"'), 366)
        cells = ET.fromstring(svg).findall(".//*[@data-date]")
        self.assertEqual([cell.get("data-date") for cell in cells], [str(leap)])
        # Thursday, four rows below Sunday.
        self.assertEqual(cells[0].get("y"), str(20 + 4 * 14))
