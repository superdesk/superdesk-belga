import logging
from bson import ObjectId

from pymongo.errors import PyMongoError

from superdesk.commands import cli

from planning.types import PlanningTemplateResource
from planning.types.unified import CoverageItem, CoverageAssignedTo, CoveragePlanning
from planning.unified.metadata.common import load_vocabs_data, VocabsSyncData

logger = logging.getLogger(__name__)


@cli.command("events_template:migrate_coverages")
async def migrate_event_template_coverages_cli() -> None:
    """
    Migrate embedded_planning data into the top level coverage field

    Example:
    ::

        $ python manage.py events_template:migrate_coverages

    """

    await migrate_event_template_coverages()


async def migrate_event_template_coverages() -> None:
    service = PlanningTemplateResource.get_service()
    query = {"data.embedded_planning.0": {"$exists": True}}
    count = service.mongo.count_documents(query)
    logger.info(f"Found {count} templates with embedded_planning")

    vocabs = await load_vocabs_data()
    updated_templates = 0
    failed_template_ids: list[str] = []
    for template in service.mongo.find(query):
        try:
            coverages = _get_coverages_from_embedded_planning(template, vocabs)
        except Exception:
            # Log the exception, and allow others to continue
            logger.exception(
                f"Failed to retrieve list of coverages for template {template['_id']}"
            )
            failed_template_ids.append(str(template["_id"]))
            continue

        if _update_template(template["_id"], coverages):
            updated_templates += 1
        else:
            failed_template_ids.append(str(template["_id"]))

    if len(failed_template_ids):
        logger.warning(
            f"Failed to update the following templates: {failed_template_ids}"
        )
    logger.info(f"Updated: {updated_templates} / {count} templates")


def _get_coverages_from_embedded_planning(
    template: dict, vocabs: VocabsSyncData
) -> list[dict]:
    coverages: list[dict] = []
    data = template.get("data") or {}
    for embedded_planning in data.get("embedded_planning") or []:
        for coverage_dict in embedded_planning.get("coverages") or []:
            news_coverage_status = (
                coverage_dict.get("news_coverage_status") or "ncostat:int"
            )
            coverage = CoverageItem(
                original_creator=data["original_creator"],
                version_creator=data.get("version_creator") or data["original_creator"],
                firstcreated=data["firstcreated"],
                versioncreated=data["versioncreated"],
                coverage_id=coverage_dict["coverage_id"],
                news_coverage_status=vocabs.coverage_states[news_coverage_status],
                assigned_to=CoverageAssignedTo(
                    user=coverage_dict.get("user"),
                    desk=coverage_dict.get("desk"),
                ),
                planning=CoveragePlanning(
                    g2_content_type=coverage_dict["g2_content_type"],
                    scheduled=coverage_dict["scheduled"],
                    slugline=coverage_dict.get("slugline"),
                    language=coverage_dict.get("language"),
                    internal_note=coverage_dict.get("internal_note"),
                    ednote=coverage_dict.get("ednote"),
                ),
            )
            coverages.append(coverage.to_dict())

    return coverages


def _update_template(template_id: ObjectId, coverages: list[dict]) -> bool:
    service = PlanningTemplateResource.get_service()

    try:
        updates: dict = {"$unset": {"data.embedded_planning": ""}}
        if len(coverages):
            updates["$set"] = {"data.coverages": coverages}

        result = service.mongo.update_one({"_id": template_id}, updates)

        return result.modified_count == 1
    except PyMongoError:
        # Log the exception, and allow others to continue
        logger.exception(f"Failed to update the template {template_id}")
        return False
