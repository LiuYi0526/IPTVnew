import unittest
from epg_fixtures import CHANNEL, DAY, replies, response
from RTHK import get_epgs_RTHK


class RthkTest(unittest.IsolatedAsyncioTestCase):
    async def test_redirect(self):
        redirect = response(status=302)
        redirect.headers['location'] = 'https://www.rthk.hk/timetable/'
        with replies(redirect) as get:
            ret = await get_epgs_RTHK(CHANNEL, DAY)
        self.assertFalse(get.call_args.kwargs['follow_redirects'])
        self.assertFalse(ret['retryable'])
        self.assertIn('/timetable/', ret['msg'])
        self.assertEqual(ret['epgs'], [])
