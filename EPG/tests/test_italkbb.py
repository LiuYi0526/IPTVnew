import datetime
import unittest
from unittest.mock import AsyncMock, patch

import italkbb


class ITalkBBTest(unittest.IsolatedAsyncioTestCase):
    def test_beijing_midnight(self):
        midnight = datetime.datetime(2026, 12, 27, tzinfo=italkbb.ITALKBB_TIMEZONE)
        hour = datetime.timedelta(hours=1)
        for stop, expected in [(midnight - hour, 0), (midnight, 0), (midnight + hour, 1)]:
            item = dict(starttime=midnight - 2 * hour, endtime=stop)
            self.assertEqual(italkbb._coverage([item], midnight.date()), (expected, stop))

    async def test_epg_conversion_filters_and_sorts_programmes(self):
        programmes = [
            {
                "id": "second",
                "name": "Second programme",
                "start_at": 1792300000,
                "duration": 1800,
            },
            {
                "id": "first",
                "name": "First programme",
                "start_at": 1792290000,
                "end_at": 1792293600,
            },
            {
                "id": "invalid",
                "name": "",
                "start_at": 1792280000,
                "end_at": 1792283600,
            },
        ]
        channel = {
            "id": "italkbb_test",
            "name": "Test",
            "id0": "test",
            "source": "italkbb",
        }

        with patch(
            "italkbb._fetch_italkbb_epg",
            new=AsyncMock(return_value=programmes),
        ):
            result = await italkbb.get_epgs_italkbb(channel)

        self.assertEqual(1, result["success"])
        self.assertTrue(result["partial"])
        self.assertEqual(
            ["First programme", "Second programme"],
            [item["title"] for item in result["epgs"]],
        )
        self.assertEqual("italkbb_test", result["epgs"][0]["channel_id"])
        self.assertEqual(
            italkbb.ITALKBB_TIMEZONE,
            result["epgs"][0]["starttime"].tzinfo,
        )
        self.assertEqual(
            datetime.timedelta(seconds=1800),
            result["epgs"][1]["endtime"]
            - result["epgs"][1]["starttime"],
        )

    async def test_channel_list_excludes_channels_without_dvr(self):
        payload = {
            "lives": [
                {"id": "with-dvr", "name": "With DVR", "show_dvr": True},
                {"id": "without-dvr", "name": "No DVR", "show_dvr": False},
            ],
        }

        with patch(
            "italkbb._request_italkbb_json",
            new=AsyncMock(return_value=payload),
        ):
            channels = await italkbb.get_channels_italkbb()

        self.assertEqual([
            {
                "id": "italkbb_with-dvr",
                "name": "With DVR",
                "id0": "with-dvr",
                "source": "italkbb",
            },
        ], channels)


if __name__ == "__main__":
    unittest.main()
