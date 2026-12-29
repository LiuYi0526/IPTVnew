import ast
import asyncio
import datetime
import json
from pathlib import Path
import unittest
from unittest.mock import AsyncMock, patch

import hbtv
import shanxi
import yntv
from provincial_epg import BEIJING, DAY, ResponseCache, day_start

DATE = datetime.date(2026, 12, 29)
CHANNEL = {'id': 'test', 'id0': 'test'}


class ParsingTest(unittest.TestCase):
    def test_hubei_overlap_duplicates_partial_and_midnight(self):
        rows = [
            {'name': 'Late', 'starttime': '2026-12-29 23:30', 'endtime': '2026-12-30 00:30'},
            {'name': 'News', 'startime': '2026-12-29 23:00', 'endtime': '2026-12-30 01:00'},
            {'name': 'Duplicate', 'starttime': '2026-12-29 23:00', 'endtime': '2026-12-29 23:30'},
            {'name': 'Bad', 'starttime': 'bad', 'endtime': 'bad'},
        ]
        ret = hbtv.parse_schedule({'code': 200, 'data': rows}, CHANNEL, DATE)
        self.assertTrue(ret['success'])
        self.assertTrue(ret['partial'])
        self.assertEqual([p['title'] for p in ret['epgs']], ['News', 'Late'])
        self.assertEqual(ret['epgs'][0]['endtime'], ret['epgs'][1]['starttime'])
        self.assertEqual(ret['epgs'][1]['endtime'].date(), DATE + DAY)
        self.assertEqual(ret['epgs'][0]['starttime'].utcoffset(), datetime.timedelta(hours=8))
        self.assertEqual(hbtv.parse_schedule({'code': 200, 'data': []}, CHANNEL, DATE)['epgs'], [])
        with self.assertRaises(ValueError):
            hbtv.parse_schedule({'code': 403}, CHANNEL, DATE)

    def test_shanxi_jsonp_and_next_day_clipping(self):
        rows = [
            dict(name='Night', start_time='2026-12-29 23:00:00', end_time='2026-12-30 07:00:00'),
            dict(name='Next', start_time='2026-12-30 00:30:00', end_time='2026-12-30 01:30:00'),
            dict(name='Zero', start_time='2026-12-29 22:00:00', end_time='2026-12-29 22:00:00'),
        ]
        parsed = shanxi.parse_file('liveList.jsonpCallback(' + json.dumps(rows) + ');')
        today = shanxi.parse_schedule(parsed, CHANNEL, DATE)
        tomorrow = shanxi.parse_schedule(parsed, CHANNEL, DATE + DAY)
        self.assertEqual(len(today['epgs']), 1)
        self.assertEqual(len(tomorrow['epgs']), 1)
        self.assertEqual(today['epgs'][0]['endtime'], tomorrow['epgs'][0]['starttime'])
        self.assertFalse(today['partial'])
        with self.assertRaises(ValueError):
            shanxi.parse_file('<html>unavailable</html>')

    def test_yunnan_placeholders_missing_duration_and_day_end(self):
        start = int(day_start(DATE).timestamp())
        rows = [
            dict(id=1, name='00:00 精彩节目', start=start, duration=3600),
            dict(id=2, name='01:00 News', start=start + 3600),
            dict(id=3, name='02:00 Film', start=start + 7200, duration=79199),
        ]
        ret = yntv.parse_schedule({'lists': rows}, CHANNEL, DATE)
        self.assertTrue(ret['success'])
        self.assertEqual([p['title'] for p in ret['epgs']], ['News', 'Film'])
        self.assertEqual(ret['epgs'][0]['endtime'], ret['epgs'][1]['starttime'])
        self.assertEqual(ret['epgs'][-1]['endtime'], day_start(DATE) + DAY)
        self.assertEqual(yntv.parse_schedule({'lists': rows[:1]}, CHANNEL, DATE)['epgs'], [])
        malformed = yntv.parse_schedule({'lists': [dict(name='Bad', start='x')]}, CHANNEL, DATE)
        self.assertFalse(malformed['success'])

    def test_registered_channels_are_provincial_and_unique(self):
        tree = ast.parse(Path('gen_xml.py').read_text(encoding='utf-8'))
        channels = next(ast.literal_eval(node.value) for node in ast.walk(tree)
                        if isinstance(node, ast.Assign)
                        and any(isinstance(t, ast.Name) and t.id == 'channels' for t in node.targets))
        ids = [c['id'] for c in channels]
        self.assertEqual(len(ids), len(set(ids)))
        expected = {'hbtv': 6, 'shanxi': 6, 'yntv': 4}
        for source, count in expected.items():
            rows = [c for c in channels if c['source'] == source]
            self.assertEqual(len(rows), count)
        self.assertEqual({c['id0'] for c in channels if c['source'] == 'shanxi'}, shanxi.KEYS)


class ProviderTest(unittest.IsolatedAsyncioTestCase):
    async def test_cache_shares_concurrent_downloads_and_retries_failure(self):
        cache = ResponseCache(120)
        load = AsyncMock(side_effect=[ValueError('bad response'), ['ok']])
        with self.assertRaises(ValueError):
            await cache.get('a', load)
        results = await asyncio.gather(cache.get('a', load), cache.get('a', load))
        self.assertEqual(results, [['ok'], ['ok']])
        self.assertEqual(load.await_count, 2)

    async def test_cache_expires(self):
        cache = ResponseCache(120)
        load = AsyncMock(side_effect=[['first'], ['second']])
        await cache.get('a', load)
        expires, task = cache.entries['a']
        cache.entries['a'] = (0, task)
        self.assertEqual(await cache.get('a', load), ['second'])

    async def test_provincial_sources_generate_xmltv_with_beijing_times(self):
        import os
        import tempfile
        import xml.etree.ElementTree as ET
        import gen_xml

        start = day_start(DATE).replace(hour=23)
        for source in ('hbtv', 'shanxi', 'yntv'):
            item = dict(channel_id=source, title='Night news', desc='',
                        starttime=start, endtime=start + datetime.timedelta(hours=2))
            _, mode, offsets = gen_xml.EPG_SOURCE_CONFIGS[source]
            handler = AsyncMock(side_effect=[
                dict(success=1, epgs=[item]),
                *[dict(success=1, epgs=[]) for _ in range(len(offsets) - 1)],
            ])
            with tempfile.TemporaryDirectory() as directory, patch.dict(
                    gen_xml.EPG_SOURCE_CONFIGS, {source: (handler, mode, offsets)}), patch.object(
                    gen_xml, '_write_report'):
                filename = os.path.join(directory, 'epg.xml')
                await gen_xml.gen_xml([dict(id=source, id0='test', name=source, source=source)], filename)
                programme = ET.parse(filename).getroot().find('programme')
                self.assertEqual(programme.get('start'), '20261229230000 +0800')
                self.assertEqual(programme.get('stop'), '20261230010000 +0800')
                self.assertEqual(programme.get('channel'), source)
                self.assertEqual(handler.await_count, len(offsets))

    async def test_provider_errors_follow_existing_contract(self):
        for module, handler, key in [
            (hbtv, hbtv.get_epgs_hbtv, '99180001000000050000000000000204'),
            (shanxi, shanxi.get_epgs_shanxi, 'SXTV1'),
            (yntv, yntv.get_epgs_yntv, 'yunnanweishi'),
        ]:
            with self.subTest(provider=module.__name__), patch.object(
                    module, 'download', AsyncMock(side_effect=ValueError('unavailable'))):
                result = await handler(dict(id=key, id0=key), DATE)
                self.assertFalse(result['success'])
                self.assertEqual(result['epgs'], [])
                self.assertIn('unavailable', result['msg'])
