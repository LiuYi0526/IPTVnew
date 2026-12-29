# -*- coding:utf-8 -*-
"""Shanxi provincial EPG; SXTV1 through SXTV6 only."""
import datetime
import json
import re

from provincial_epg import BEIJING, ResponseCache, download, failure, local_time, programmes

CACHE = ResponseCache(120)
KEYS = {f'SXTV{number}' for number in range(1, 7)}


def parse_file(text):
    match = re.fullmatch(r'liveList\.jsonpCallback\((.*)\);?', text.strip(), re.S)
    if not match:
        raise ValueError('Expected Shanxi JSONP programme guide')
    rows = json.loads(match[1])
    if not isinstance(rows, list):
        raise ValueError('Expected Shanxi programme list')
    return rows


def parse_schedule(rows, channel, dt):
    def convert(row):
        begin = local_time(row['start_time'])
        stop = local_time(row['end_time'])
        if begin == stop:
            return None
        return row['name'], begin, stop

    return programmes(rows, convert, channel, dt)


async def get_epgs_shanxi(channel, dt=None):
    dt = dt or datetime.datetime.now(BEIJING).date()
    try:
        key = channel['id0']
        if key not in KEYS:
            raise ValueError('Unknown Shanxi provincial channel')

        async def load():
            return parse_file(await download(f'https://apphhplushttps.sxrtv.com/epg/{key}.json'))

        return parse_schedule(await CACHE.get(key, load), channel, dt)
    except Exception as error:
        return failure(channel, dt, error)
