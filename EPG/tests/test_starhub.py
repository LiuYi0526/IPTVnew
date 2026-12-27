import unittest
from epg_fixtures import CHANNEL, DAY, replies, response
from starhub import get_epgs_starhub


class StarhubTest(unittest.IsolatedAsyncioTestCase):
    async def test_responses(self):
        for reply, reason in [(response(status=302), 'redirect'), (response(body=b''), 'empty body'),
                              (response(body=b'<html>'), 'HTML'), (response(body=b'{'), 'invalid JSON'),
                              (response({}), 'invalid resources'), (response({'resources': []}), '')]:
            with replies(reply), self.assertLogs(level='WARNING') as logs:
                ret = await get_epgs_starhub(CHANNEL, DAY)
            self.assertEqual(ret['success'], not reason)
            self.assertIn(reason, ret['msg'])
            for field in ('status=', 'length=', 'Content-Type=', 'channel=test', str(DAY)):
                self.assertIn(field, logs.output[0])
