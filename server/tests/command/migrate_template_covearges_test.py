from pathlib import Path

from pymongo.database import Collection

from superdesk.core import json
from superdesk.core.utils import str_to_date

from planning.types import PlanningTemplateResource

from belga.command.event_template_coverage_migrate import (
    migrate_event_template_coverages,
)
from .. import TestCase


class MigrateTemplateCoveragesTest(TestCase):
    filename = "events_template.json"
    mongo: Collection

    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.mongo = PlanningTemplateResource.get_service().mongo

    def loadFixture(self):
        fixture_path = Path(__file__).resolve().parent / "fixtures" / self.filename
        with open(fixture_path, "r") as f:
            templates = json.load(f)

        self.mongo.insert_many(templates)

    async def test_migrate_event_template_coverages(self):
        self.loadFixture()
        templates = self.mongo.find({}).to_list()
        self.assertDictEqual(
            templates[0]["data"]["embedded_planning"][0]["coverages"][0],
            {
                "coverage_id": "e8662866-502b-4b1c-8fbb-ccb0553e33bb",
                "g2_content_type": "text",
                "desk": "5cf8eb6a3ea4b8bc059d7942",
                "user": None,
                "language": "fr",
                "news_coverage_status": "ncostat:int",
                "scheduled": "2026-02-26T23:00:12.000Z",
                "slugline": "callenger-pro-league royal-olympic",
                "internal_note": "dont be late",
                "ednote": "someone will be there on time",
            },
        )
        self.assertDictEqual(
            templates[0]["data"]["embedded_planning"][0]["coverages"][1],
            {
                "coverage_id": "4f58b22b-6ca2-4d2a-8d39-3cfaa6cda574",
                "g2_content_type": "text",
                "desk": "5cf8de6065853146a0123f1b",
                "user": "6cf8de6065853146a0123f1b",
                "language": "nl",
                "news_coverage_status": "ncostat:notdec",
                "scheduled": "2026-02-27T02:00:12.000Z",
            },
        )
        self.assertDictEqual(
            templates[0]["data"]["embedded_planning"][0]["coverages"][2],
            {
                "coverage_id": "f853f7c4-99e4-434b-bb39-9d23f346c3af",
                "g2_content_type": "picture",
                "desk": "5d106ea5ee964c1235f09183",
                "user": None,
                "language": "nl",
                "news_coverage_status": "ncostat:int",
                "scheduled": "2026-02-27T01:00:12.000Z",
            },
        )

        await migrate_event_template_coverages()
        templates = self.mongo.find({}).to_list()
        self.assertNotIn("embedded_planning", templates[0]["data"])

        # Check that all original/version creators are the same (from the top level event)
        coverages = templates[0]["data"]["coverages"]
        self.assertEqual(
            {
                coverages[0]["original_creator"],
                coverages[0]["version_creator"],
                coverages[1]["original_creator"],
                coverages[1]["version_creator"],
                coverages[2]["original_creator"],
                coverages[2]["version_creator"],
            },
            {"5d14795bf083d51dd2aec063"},
        )
        # Check that all first/version created datetimes are the same (from the top level event)
        self.assertEqual(
            {
                str_to_date(coverages[0]["firstcreated"]),
                str_to_date(coverages[1]["firstcreated"]),
                str_to_date(coverages[2]["firstcreated"]),
            },
            {str_to_date("2026-02-19T12:13:06.000Z")},
        )
        self.assertEqual(
            {
                str_to_date(coverages[0]["versioncreated"]),
                str_to_date(coverages[1]["versioncreated"]),
                str_to_date(coverages[2]["versioncreated"]),
            },
            {str_to_date("2026-02-26T13:43:02.000Z")},
        )

        # Now check the unique coverage specific metadata
        # 1st Coverage
        self.assertEqual(
            coverages[0]["coverage_id"], "e8662866-502b-4b1c-8fbb-ccb0553e33bb"
        )
        self.assertEqual(
            coverages[0]["news_coverage_status"],
            {"qcode": "ncostat:int", "name": "coverage intended", "label": "Planned"},
        )
        self.assertDictContains(
            coverages[0]["assigned_to"],
            {"desk": "5cf8eb6a3ea4b8bc059d7942", "user": None},
        )
        self.assertEqual(
            str_to_date(coverages[0]["planning"]["scheduled"]),
            str_to_date("2026-02-26T23:00:12.000Z"),
        )
        self.assertDictContains(
            coverages[0]["planning"],
            {
                "g2_content_type": "text",
                "slugline": "callenger-pro-league royal-olympic",
                "language": "fr",
                "internal_note": "dont be late",
                "ednote": "someone will be there on time",
            },
        )

        # 2nd Coverage
        self.assertEqual(
            coverages[1]["coverage_id"], "4f58b22b-6ca2-4d2a-8d39-3cfaa6cda574"
        )
        self.assertEqual(
            coverages[1]["news_coverage_status"],
            {
                "qcode": "ncostat:notdec",
                "name": "coverage not decided yet",
                "label": "On merit",
            },
        )
        self.assertDictContains(
            coverages[1]["assigned_to"],
            {"desk": "5cf8de6065853146a0123f1b", "user": "6cf8de6065853146a0123f1b"},
        )
        self.assertEqual(
            str_to_date(coverages[1]["planning"]["scheduled"]),
            str_to_date("2026-02-27T02:00:12.000Z"),
        )
        self.assertDictContains(
            coverages[1]["planning"],
            {
                "g2_content_type": "text",
                "slugline": None,
                "language": "nl",
                "internal_note": None,
                "ednote": None,
            },
        )

        # 3rd Coverage
        self.assertEqual(
            coverages[2]["coverage_id"], "f853f7c4-99e4-434b-bb39-9d23f346c3af"
        )
        self.assertEqual(
            coverages[2]["news_coverage_status"],
            {"qcode": "ncostat:int", "name": "coverage intended", "label": "Planned"},
        )
        self.assertDictContains(
            coverages[2]["assigned_to"],
            {"desk": "5d106ea5ee964c1235f09183", "user": None},
        )
        self.assertEqual(
            str_to_date(coverages[2]["planning"]["scheduled"]),
            str_to_date("2026-02-27T01:00:12.000Z"),
        )
        self.assertDictContains(
            coverages[2]["planning"],
            {
                "g2_content_type": "picture",
                "slugline": None,
                "language": "nl",
                "internal_note": None,
                "ednote": None,
            },
        )
