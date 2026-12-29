# -*- coding:utf-8 -*-
"""Yunnan provincial EPG from the official Yunshi website."""
import datetime
import json
import re

from provincial_epg import BEIJING, DAY, day_start, download, failure, programmes, timestamp

EPG_URL = 'https://yntv-api.yntv.cn/index/jmd/getJmd'
KEYS = {'yunnanweishi', 'yunnandushi', 'yunnangonggong', 'yunnanguoji'}


def parse_schedule(payload, channel, dt):
    rows = payload['lists']
    end = day_start(dt) + DAY

    def convert(row):
        title = re.sub(r'^\d{2}:\d{2}(?:\s+|$)', '', str(row.get('name') or '').strip()).strip()
        if str(row.get('id')) == '1' or title == '精彩节目':
            return None
        begin = timestamp(row['start'])
        duration = float(row.get('duration') or 0)
        stop = begin + datetime.timedelta(seconds=duration) if 0 < duration <= 86400 else end
        stop = min(stop, end)
        if stop == end - datetime.timedelta(seconds=1):
            stop = end
        return title, begin, stop

    return programmes(rows, convert, channel, dt)


async def get_epgs_yntv(channel, dt=None):
    dt = dt or datetime.datetime.now(BEIJING).date()
    try:
        if channel['id0'] not in KEYS:
            raise ValueError('Unknown Yunnan provincial channel')
        text = await download(EPG_URL, params={'name': channel['id0'], 'da': str(dt)},
                              headers={'Referer': 'https://www.yntv.cn/live.html',
                                       'Origin': 'https://www.yntv.cn',
                                       'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                                                     'AppleWebKit/537.36 (KHTML, like Gecko) '
                                                     'Chrome/140.0.0.0 Safari/537.36'})
        return parse_schedule(json.loads(text), channel, dt)
    except Exception as error:
        return failure(channel, dt, error)
