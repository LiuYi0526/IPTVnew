# -*- coding:utf-8 -*-
import asyncio
import datetime
import logging
from weakref import WeakKeyDictionary, WeakValueDictionary
import httpx

headers = {
    'Accept': 'application/json, text/javascript, */*',
    'Api-Language': 'zh_TW',
}


# Each asyncio.run starts a fresh batch of schedules.
_schedule_caches = WeakKeyDictionary()
_schedule_locks = WeakValueDictionary()


async def _get_schedule(channel_id, dt):
    loop = asyncio.get_running_loop()
    cache = _schedule_caches.setdefault(loop, {})
    key = (channel_id, dt)
    lock = _schedule_locks.setdefault((loop, key), asyncio.Lock())
    async with lock:
        if key in cache:
            return cache[key]
        data = await _fetch_schedule(channel_id, dt)
        if data:
            cache[key] = data
        return data


async def _fetch_schedule(channel_id, dt):
    url = f'https://www.tdm.com.mo/api/v1.0/program-list/{dt}?channelId={channel_id}'
    async with httpx.AsyncClient() as client:
        res = await client.get(url, headers=headers, timeout=8)
    res.raise_for_status()
    return res.json()['data']


def _schedule_time(item):
    return datetime.datetime.strptime(item['date'], '%Y-%m-%d %H:%M:%S')


async def get_epgs_tdm(channel, dt):
    channel_id, upstream = channel['id'], channel['id0']
    try:
        data = await _get_schedule(upstream, dt)
        if not isinstance(data, list):
            raise TypeError('invalid schedule')
    except Exception as exc:
        return dict(success=0, epgs=[], ban=0, msg=f'{channel_id} {dt}: {type(exc).__name__}')

    slots = {}
    for item in data:
        try:
            title = item['title']
            if isinstance(title, str) and title.strip():
                slots[_schedule_time(item)] = item
        except (TypeError, KeyError, ValueError):
            continue
    if not slots:
        return dict(success=int(not data), epgs=[], ban=0, retryable=False,
                    msg='no valid schedule entries' if data else '')

    starts = sorted(slots)
    tomorrow = dt + datetime.timedelta(days=1)
    skipped = len(data) - len(starts)
    issues = [f'skipped={skipped}'] if skipped else []
    try:
        following = await _get_schedule(upstream, tomorrow)
        stop = _schedule_time(following[0])
        if stop <= starts[-1] or stop.date() != tomorrow:
            raise ValueError('invalid next start')
    except Exception as exc:
        stop = datetime.datetime.combine(tomorrow, datetime.time.min)
        if stop <= starts[-1]:
            stop = starts[-1] + datetime.timedelta(minutes=30)
        issues.append(f'next schedule {type(exc).__name__}, estimated stop={stop}')
        logging.warning('%s %s %s', channel_id, dt, issues[-1])

    epgs = []
    async with httpx.AsyncClient() as client:
        for start, end in zip(starts, starts[1:] + [stop]):
            item = slots[start]
            desc = ''
            if item.get('slug'):
                try:
                    url = f"https://www.tdm.com.mo/api/v1.0/program/{item['slug']}/details"
                    res = await client.get(url, headers=headers, timeout=8)
                    res.raise_for_status()
                    detail = res.json()['data']
                    if isinstance(detail, dict) and isinstance(detail.get('content'), str):
                        desc = detail['content']
                except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                    logging.warning('%s %s detail %s', channel_id, start, type(exc).__name__)
            epgs.append(dict(channel_id=channel_id, title=item['title'], desc=desc,
                             starttime=start, endtime=end))
    return dict(success=1, epgs=epgs, partial=bool(issues), msg='; '.join(issues), ban=0)
