from unittest.mock import AsyncMock, patch

import aiohttp
from aioresponses import aioresponses
from superdesk.tests import IsolatedAsyncioTestCase

from belga.contacts import BelgaContactsProxy
from belga.planning_exports.common import get_formatted_contacts


class BelgaContactsTestCase(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = aiohttp.ClientSession()
        self.addAsyncCleanup(self.client.close)
        self.service = BelgaContactsProxy("https://contacts/api/", "", "", "")
        self.service.http_session = AsyncMock(return_value=self.client)
        self.service.auth.get_token = AsyncMock(return_value="token")

    @aioresponses()
    async def test_batch_keeps_valid_contacts_and_skips_unavailable_ids(self, http):
        http.get(
            "https://contacts/api/contacts/1",
            payload={"id": 1, "active": True, "createDate": "2026-01-01T00:00:00"},
        )
        http.get("https://contacts/api/contacts/2", status=404)

        cursor = await self.service.search_ids(["1", "2"])
        self.assertEqual(["1"], [contact["_id"] for contact in await cursor.to_list()])

    @aioresponses()
    async def test_unexpected_errors_are_not_treated_as_missing(self, http):
        http.get("https://contacts/api/contacts/2", status=503)
        with self.assertRaises(aiohttp.ClientResponseError):
            await self.service.find_one_async(None, _id="2")

    @aioresponses()
    async def test_exports_skip_unavailable_contacts_and_keep_valid_details(self, http):
        http.get("https://contacts/api/contacts/2", status=404)
        http.get(
            "https://contacts/api/contacts/1",
            payload={
                "id": 1,
                "active": True,
                "createDate": "2026-01-01T00:00:00",
                "firstName": "Jane",
                "lastName": "Doe",
                "infos": [
                    {"type": "EMAIL", "public": True, "value": "jane@example.com"}
                ],
            },
        )
        event = {"event_contact_info": ["2", "1"]}
        with patch(
            "belga.planning_exports.common.get_resource_service",
            return_value=self.service,
        ):
            contacts = await get_formatted_contacts(event)
        self.assertEqual(1, len(contacts))
        self.assertEqual("Jane Doe", contacts[0]["name"])
        self.assertEqual(["jane@example.com"], contacts[0]["email"])
        self.assertEqual(["2", "1"], event["event_contact_info"])
