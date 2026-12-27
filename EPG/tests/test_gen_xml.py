import datetime
import os
import tempfile
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import AsyncMock, patch

import gen_xml


class GenXmlTest(unittest.IsolatedAsyncioTestCase):
    async def test_partial_and_invalid_records(self):
        start = datetime.datetime(2026, 12, 27)
        item = dict(channel_id='x', title='Test', starttime=start,
                    endtime=start + datetime.timedelta(hours=1))
        for items, partial, state in [
            ([item], True, gen_xml.EPG_PARTIAL),
            ([], True, gen_xml.EPG_FAILED),
            ([item, dict(item, title=' '), dict(item, endtime=start)], False, gen_xml.EPG_PARTIAL),
        ]:
            handler = AsyncMock(return_value=dict(success=1, epgs=items, partial=partial))
            result = await gen_xml._fetch_epgs_with_retries({'id': 'x'}, handler, 'plain', None)
            self.assertEqual(result, (items[:1], state))
            handler.assert_awaited_once()

    async def test_icable_news_has_six_four_hour_slots_per_hong_kong_day(self):
        class FixedDatetime(datetime.datetime):
            @classmethod
            def now(cls, tz=None):
                # It is already the next day in Hong Kong.
                current = cls(2026, 12, 15, 16, 30, tzinfo=datetime.timezone.utc)
                return current.astimezone(tz)

        channel = {
            'id': 'i-cable_110',
            'name': '110 直播新聞台 *',
            'source': 'static',
            'epg_title': '直播新聞::最快最新',
            'slot_hours': 4,
        }
        with tempfile.TemporaryDirectory() as directory:
            cwd = os.getcwd()
            os.chdir(directory)
            try:
                with patch.object(gen_xml.datetime, 'datetime', FixedDatetime):
                    await gen_xml.gen_xml([channel], 'test.xml', max_concurrency=1)
                root = ET.parse('test.xml').getroot()
            finally:
                os.chdir(cwd)

        self.assertEqual('110 直播新聞台 *', root.findtext('channel/display-name'))
        programmes = root.findall('programme')
        self.assertEqual(18, len(programmes))
        boundaries = [
            f'202612{day}{hour:02d}0000 +0800'
            for day in (15, 16, 17)
            for hour in range(0, 24, 4)
        ] + ['20261218000000 +0800']
        for programme, start, stop in zip(programmes, boundaries, boundaries[1:]):
            self.assertEqual('i-cable_110', programme.get('channel'))
            self.assertEqual('直播新聞::最快最新', programme.findtext('title'))
            self.assertEqual(start, programme.get('start'))
            self.assertEqual(stop, programme.get('stop'))

    async def test_static_epg_accepts_a_different_title_and_slot_length(self):
        result = await gen_xml.get_epgs_static({
            'id': 'another_channel',
            'epg_title': 'Local News',
            'slot_hours': 5,
        }, (0,))

        self.assertTrue(result['success'])
        programmes = result['epgs']
        self.assertEqual([0, 5, 10, 15, 20], [
            programme['starttime'].hour for programme in programmes
        ])
        self.assertTrue(all(
            programme['title'] == 'Local News'
            and programme['channel_id'] == 'another_channel'
            for programme in programmes
        ))
        self.assertEqual(
            programmes[0]['starttime'] + datetime.timedelta(days=1),
            programmes[-1]['endtime'],
        )

    async def test_invalid_epg_text_is_logged_and_cleaned_without_losing_logo(self):
        logo = 'https://example.com/nick-jr.png?a=1&b=2'
        channel = {
            'id': 'tvb_CNIJR',
            'name': 'Nick Jr',
            'logo': logo,
        }
        original_desc = 'A sing\x02along & a space adventure'
        programme = {
            'channel_id': channel['id'],
            'starttime': datetime.datetime(
                2026, 12, 7, 21, 49, tzinfo=datetime.timezone.utc,
            ),
            'endtime': datetime.datetime(
                2026, 12, 7, 21, 53, tzinfo=datetime.timezone.utc,
            ),
            'title': 'Tim Rex Sing Alongs',
            'desc': original_desc,
        }

        with tempfile.TemporaryDirectory() as directory:
            cwd = os.getcwd()
            os.chdir(directory)
            try:
                with patch.object(
                    gen_xml, 'get_epgs', AsyncMock(return_value=([programme], gen_xml.EPG_OK)),
                ), self.assertLogs(level='WARNING') as logs:
                    await gen_xml.gen_xml([channel], 'test.xml', max_concurrency=1)
                root = ET.parse('test.xml').getroot()
            finally:
                os.chdir(cwd)

        self.assertEqual(logo, root.find('channel/icon').get('src'))
        item = root.find('programme')
        self.assertEqual(channel['id'], item.get('channel'))
        self.assertEqual('20261208054900 +0800', item.get('start'))
        self.assertEqual(programme['title'], item.findtext('title'))
        self.assertEqual('A singalong & a space adventure', item.findtext('desc'))
        self.assertEqual(original_desc, programme['desc'])
        self.assertEqual(1, len(logs.output))
        self.assertIn(
            "channel='tvb_CNIJR', start=2026-12-08T05:49:00+08:00, "
            'field=desc, chars=U+0002',
            logs.output[0],
        )

    def test_valid_unicode_and_whitespace_are_preserved(self):
        text = '\u7bc0\u76ee \U0001f4fa\t\n\r'
        self.assertEqual(
            text,
            gen_xml._xml_text(text, channel_id='test', field='title'),
        )
