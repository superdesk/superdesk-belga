from datetime import datetime, timezone

from superdesk.flask import render_template
from superdesk.tests import IsolatedAsyncioTestCase
from app import get_app


class AssignmentMailsTests(IsolatedAsyncioTestCase):
    app = get_app()
    event = {
        "name": "Tech Expo 2024",
        "_id": "67890",
        "calendars": [{"name": "Upcoming Events"}, {"name": "Industry Conferences"}],
        "slugline": "Innovations in Technology",
        "definition_short": "A showcase of the latest advancements in technology",
        "ednote": "Focus on new AI products.",
        "internal_note": "Coordinate with the marketing team for live coverage.",
        "related_items": [
            {
                "guid": "urn:belga.be:360archive:50457251",
                "headline": "AI Breakthroughs in 2024",
            },
            {
                "guid": "urn:belga.be:360archive:98765",
                "slugline": "Future of Tech Expos",
            },
        ],
    }
    assignment = {"name": "New Product"}

    async def test_assignment_data(self):
        async with self.app.app_context():
            rendered = await render_template(
                "assignment_details_email.html",
                event=self.event,
                assignment=self.assignment,
                app=self.app,
            )
            self.assertIn("<h3>Event: Tech Expo 2024</h3>", rendered)
            self.assertIn(
                "<p><strong>Calendars:</strong> Upcoming Events, Industry Conferences</p>",
                rendered,
            )
            self.assertIn(
                "<p><strong>Event Topic:</strong> Innovations in Technology</p>",
                rendered,
            )
            self.assertIn(
                "<p><strong>Description:</strong> A showcase of the latest advancements in technology</p>",
                rendered,
            )
            self.assertIn(
                "<p><strong>Ed Note:</strong> Focus on new AI products.</p>", rendered
            )
            self.assertIn(
                "<p><strong>Internal Note:</strong> Coordinate with the marketing team for live coverage.</p>",
                rendered,
            )
            self.assertIn("<h3>Related Articles:</h3>", rendered)
            self.assertIn(
                (
                    '<a href="https://www.belgabox.be/belgabox/fo/detail?'
                    "contentType=news&targetSide=Right&id=50457251&parentId="
                    '50457251&isArchive=true">View Article</a>'
                ),
                rendered,
            )
            self.assertIn(
                (
                    '<a href="https://www.belgabox.be/belgabox/fo/detail?'
                    "contentType=news&targetSide=Right&id=98765&parentId="
                    '98765&isArchive=true">View Article</a>'
                ),
                rendered,
            )

    async def test_assignment_without_planning_item_keeps_event_details(self):
        async with self.app.app_context():
            event = {**self.event, "related_items": []}
            for suffix in ("html", "txt"):
                rendered = await render_template(
                    f"assignment_details_email.{suffix}",
                    event=event,
                    assignment={},
                )
                self.assertIn("Assignment: Tech Expo 2024", rendered)
                self.assertIn("Event: Tech Expo 2024", rendered)
                self.assertIn("Innovations in Technology", rendered)
                self.assertIn(
                    "A showcase of the latest advancements in technology", rendered
                )

    async def test_email_formats_deadline_in_default_timezone_and_hides_all_day_times(
        self,
    ):
        async with self.app.app_context():
            event = {
                **self.event,
                "dates": {
                    "start": datetime(2025, 1, 10, tzinfo=timezone.utc),
                    "end": datetime(2025, 1, 11, tzinfo=timezone.utc),
                    "tz": "America/New_York",
                    "all_day": True,
                },
                "accreditation_deadline": datetime(
                    2025, 1, 10, 10, 30, tzinfo=timezone.utc
                ),
            }

            for suffix in ("html", "txt"):
                rendered = await render_template(
                    f"assignment_details_email.{suffix}",
                    event=event,
                    assignment=self.assignment,
                )
                self.assertIn("ALL DAY 10/01/2025", rendered)
                self.assertIn("10/01/2025 11:30", rendered)
                self.assertNotIn("01:00", rendered)

    async def test_email_shows_all_day_event_date_range_without_timezone_shift(self):
        async with self.app.app_context():
            for end, expected in (
                (datetime(2026, 7, 1, tzinfo=timezone.utc), "ALL DAY 01/07/2026"),
                (
                    datetime(2026, 7, 3, tzinfo=timezone.utc),
                    "ALL DAY 01/07/2026 - 03/07/2026",
                ),
                (None, "ALL DAY 01/07/2026"),
            ):
                event = {
                    **self.event,
                    "dates": {
                        "start": datetime(2026, 7, 1, tzinfo=timezone.utc),
                        "end": end,
                        "tz": "America/New_York",
                        "all_day": True,
                    },
                }
                for suffix in ("html", "txt"):
                    with self.subTest(end=end, suffix=suffix):
                        rendered = await render_template(
                            f"assignment_details_email.{suffix}",
                            event=event,
                            assignment=self.assignment,
                        )
                        self.assertIn(expected, rendered)
                        self.assertNotIn("30/06/2026", rendered)
                        if end is None or end.day == 1:
                            self.assertNotIn("01/07/2026 -", rendered)

    async def test_email_formats_date_only_accreditation_deadline_without_time(self):
        async with self.app.app_context():
            event = {
                **self.event,
                "accreditation_deadline": "2025-01-10",
            }

            for suffix in ("html", "txt"):
                rendered = await render_template(
                    f"assignment_details_email.{suffix}",
                    event=event,
                    assignment=self.assignment,
                )
                self.assertIn("10/01/2025", rendered)
                self.assertNotIn("10/01/2025 00:00", rendered)

    async def test_email_shows_later_end_date_without_end_time(self):
        async with self.app.app_context():
            for end, expected in (
                (
                    datetime(2025, 1, 12, tzinfo=timezone.utc),
                    "19:30 10/01/2025 - 12/01/2025",
                ),
                (
                    datetime(2025, 1, 11, tzinfo=timezone.utc),
                    "19:30 10/01/2025 - 11/01/2025",
                ),
                (datetime(2025, 1, 10, tzinfo=timezone.utc), "19:30 10/01/2025"),
                (None, "19:30 10/01/2025"),
            ):
                event = {
                    **self.event,
                    "dates": {
                        "start": datetime(2025, 1, 11, 0, 30, tzinfo=timezone.utc),
                        "end": end,
                        "tz": "America/New_York",
                        "no_end_time": True,
                    },
                }

                for suffix in ("html", "txt"):
                    with self.subTest(end=end, suffix=suffix):
                        rendered = await render_template(
                            f"assignment_details_email.{suffix}",
                            event=event,
                            assignment=self.assignment,
                        )
                        self.assertIn(expected, rendered)
                        self.assertNotIn("00:00", rendered)
                        if end is None or end.day == 10:
                            self.assertNotIn("10/01/2025 -", rendered)

    async def test_email_formats_legacy_all_day_dates_across_dst(self):
        async with self.app.app_context():
            for start, end in (
                (
                    datetime(2025, 3, 29, 23, 0, tzinfo=timezone.utc),
                    datetime(2025, 3, 30, 21, 59, tzinfo=timezone.utc),
                ),
                (
                    datetime(2025, 3, 29, 23, 0, tzinfo=timezone.utc),
                    datetime(2025, 3, 30, 21, 59, 59, 999000, tzinfo=timezone.utc),
                ),
                (
                    datetime(2025, 3, 29, 23, 0, 30, tzinfo=timezone.utc),
                    datetime(2025, 3, 30, 21, 59, 59, tzinfo=timezone.utc),
                ),
                (
                    datetime(2025, 3, 29, 23, 0, tzinfo=timezone.utc),
                    datetime(2025, 3, 30, 21, 59, 59, tzinfo=timezone.utc),
                ),
            ):
                event = {
                    **self.event,
                    "dates": {"start": start, "end": end, "tz": "Europe/Brussels"},
                }

                for suffix in ("html", "txt"):
                    with self.subTest(start=start, end=end, suffix=suffix):
                        rendered = await render_template(
                            f"assignment_details_email.{suffix}",
                            event=event,
                            assignment=self.assignment,
                        )
                        self.assertIn("ALL DAY 30/03/2025", rendered)
                        self.assertNotIn("00:00", rendered)
