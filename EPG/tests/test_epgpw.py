import unittest
from unittest.mock import AsyncMock, patch

import httpx
from epg_fixtures import CHANNEL, replies, response
import epgpw
import gen_xml


class EpgPwTest(unittest.IsolatedAsyncioTestCase):
    async def test_shape_and_network(self):
        for reply, reason in [
            (response({}), 'KeyError'), (response({'epg_list': None}), 'TypeError'),
            (response({'epg_list': {}}), 'TypeError'), (response(body=b'{'), 'JSONDecodeError'),
            (httpx.ReadTimeout(''), 'ReadTimeout'), (response({'epg_list': []}), ''),
        ]:
            with replies(reply):
                ret = await epgpw.get_epgs_epgpw(CHANNEL)
            self.assertEqual(ret['success'], not reason)
            self.assertIn(reason, ret['msg'])
            self.assertEqual(ret.get('retryable', False), reason == 'ReadTimeout')

    async def test_retry_and_order(self):
        rows = [dict(title='b', start_date='2026-12-27T02:00:00'), None,
                dict(title='a', start_date='2026-12-27T01:00:00')]
        with replies(response(status=503), response({'epg_list': rows})) as get, \
                patch('asyncio.sleep', new_callable=AsyncMock):
            items, state = await gen_xml._fetch_epgs_with_retries(
                CHANNEL, epgpw.get_epgs_epgpw, 'plain', None)
        self.assertEqual(get.await_count, 2)
        self.assertEqual(state, gen_xml.EPG_PARTIAL)
        self.assertEqual([i['title'] for i in items], ['a', 'b'])
        self.assertEqual(items[0]['endtime'], items[1]['starttime'])
