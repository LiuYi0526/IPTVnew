# -*- coding:utf-8 -*-
"""Hubei provincial EPG from the public Changjiangyun TV programme guide."""
import datetime
import json

from provincial_epg import BEIJING, download, failure, local_time, programmes

EPG_URL = 'https://cjy-iptv.hbtv.com.cn/wxcms3/remote-wx/api/cj-cloud/play/null/show'


def parse_schedule(payload, channel, dt):
    if str(payload.get('code')) != '200':
        raise ValueError(f"EPG API: {payload.get('code')} {payload.get('message', '')}")
    rows = payload.get('data')
    if rows is None:
        rows = []

    def convert(row):
        return (row['name'], local_time(row.get('starttime') or row['startime']),
                local_time(row['endtime']))

    return programmes(rows, convert, channel, dt)


async def get_epgs_hbtv(channel, dt=None):
    dt = dt or datetime.datetime.now(BEIJING).date()
    try:
        text = await download(EPG_URL,
                              params={'channelCode': channel['id0'], 'date': str(dt)},
                              headers={
                                  # Fixed header used by the public, logged-out H5 guide.
                                  'Authorization': 'RCilBnX20oXYuA2wQ0',
                                  'Referer': 'https://res.cjyun.org/',
                                  'User-Agent': 'Mozilla/5.0',
                              })
        return parse_schedule(json.loads(text), channel, dt)
    except Exception as error:
        return failure(channel, dt, error)
