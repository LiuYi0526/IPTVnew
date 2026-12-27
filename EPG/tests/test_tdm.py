import unittest
from epg_fixtures import CHANNEL, DAY, replies, response
from unittest.mock import patch
import httpx
import tdm


class TdmTest(unittest.IsolatedAsyncioTestCase):
    async def test_fallback(self):
        item = dict(date='2026-12-27 23:00:00', title='A')
        for following in [[], None, [None], httpx.ReadTimeout('')]:
            with patch.object(tdm, '_get_schedule', side_effect=[[None, item], following]) as fetch, replies():
                ret = await tdm.get_epgs_tdm(CHANNEL, DAY)
                self.assertEqual(fetch.await_args_list[0].args[1], DAY)
                self.assertTrue(ret['partial'])
                self.assertEqual(str(ret['epgs'][0]['endtime']), '2026-12-28 00:00:00')
        with patch.object(tdm, '_get_schedule', return_value=[]) as fetch:
            self.assertEqual((await tdm.get_epgs_tdm(CHANNEL, DAY))['success'], 1)
            fetch.assert_awaited_once()

    async def test_details_and_cache(self):
        rows = [dict(date=f'2026-12-27 {h}:00:00', title='A', slug='a') for h in range(16,22)]
        with patch.object(tdm, '_fetch_schedule', side_effect=[
            rows, [dict(date='2026-12-28 07:00:00')]]) as fetch, replies(
            response(status=404), response(status=502), httpx.ReadTimeout(''),
            response(body=b'{'), response(dict(data=None)), response(dict(data=dict(content='ok')))):
            ret = await tdm.get_epgs_tdm(CHANNEL, DAY)
            self.assertEqual([p['desc'] for p in ret['epgs']], ['']*5 + ['ok'])
            self.assertEqual(str(ret['epgs'][-1]['endtime']), '2026-12-28 07:00:00')
            await tdm._get_schedule(CHANNEL['id0'], DAY)
            self.assertEqual(fetch.await_count, 2)
