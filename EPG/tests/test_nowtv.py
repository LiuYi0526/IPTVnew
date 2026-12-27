import unittest
from epg_fixtures import CHANNEL, DAY, replies, response
from nowtv import get_epgs_nowtv


class NowTest(unittest.IsolatedAsyncioTestCase):
    async def test_ids(self):
        for rows, success, reason in [
            ([], 0, 'matching'), ([dict(channelId=6744, programs=[])], 1, ''),
            ([dict(channelId=6744, programs=[{}])], 0, 'vimProgramId'),
        ]:
            with replies(response(dict(epgDetail=rows)), method='post') as post:
                ret = await get_epgs_nowtv(CHANNEL, [-1, 0, 1])
                self.assertEqual(ret['success'], success)
                self.assertIn(reason, ret['msg'])
                post.assert_awaited_once()
        row = dict(channelId=6744, programs=[None, dict(vimProgramId='a')])
        detail = dict(actualStartTime=1700000000000, endTime=1700000060000, progName='A')
        with replies(response(dict(epgDetail=[row])), response(dict(epgProgramList=[detail])),
                     method='post') as post:
            ret = await get_epgs_nowtv(CHANNEL, [0])
            self.assertTrue(ret['partial'])
            self.assertEqual(post.call_args.kwargs['json']['programIdList'], ['a'])
