import unittest
from epg_fixtures import CHANNEL, DAY, replies, response
from hntv import get_epgs_hntv


class HntvTest(unittest.IsolatedAsyncioTestCase):
    async def test_shape(self):
        for payload in [{}, {'programs': {}}, {'programs': None}, {'programs': []}]:
            with replies(response(payload)):
                ret = await get_epgs_hntv(CHANNEL, DAY)
            self.assertEqual(ret['success'], payload == {'programs': []})
            if not ret['success']:
                self.assertFalse(ret['retryable'])
