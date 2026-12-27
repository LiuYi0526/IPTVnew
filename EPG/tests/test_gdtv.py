import unittest
from epg_fixtures import CHANNEL, DAY, replies, response
from unittest.mock import patch
import gen_xml as g
import gdtv


class GdtvTest(unittest.IsolatedAsyncioTestCase):
    async def test_retry(self):
        bad = response(status=502)
        good = response(body=b'<epg><content time1="1700000000" time2="1700000600">A</content></epg>')
        for results, state in [([bad, good], g.EPG_OK), ([bad]*5, g.EPG_FAILED),
                               ([response(status=404)], g.EPG_FAILED)]:
            with replies(*results) as get, patch('asyncio.sleep'):
                _, actual = await g._fetch_epgs_with_retries(
                    CHANNEL, gdtv.get_epgs_gdtv, g.MODE_DATE, DAY)
                self.assertEqual((actual, get.await_count), (state, len(results)))
