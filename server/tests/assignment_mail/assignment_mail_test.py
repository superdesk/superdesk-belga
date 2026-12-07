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
