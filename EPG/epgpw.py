# -*- coding:utf-8 -*-
import httpx
import datetime
import time


EPGPW_TIMEOUT = httpx.Timeout(30, connect=10)


def _parse_epgpw(rows, channel_id):
    if not isinstance(rows, list):
        raise TypeError('epg_list')
    by_start = {}
    for row in rows:
        try:
            start = datetime.datetime.strptime(row['start_date'][:19], '%Y-%m-%dT%H:%M:%S')
            title = row['title']
            if not isinstance(title, str) or not title.strip():
                continue
            desc = row.get('desc')
            by_start.setdefault(start, dict(channel_id=channel_id, starttime=start,
                                            title=title, desc=desc if isinstance(desc, str) else ''))
        except (KeyError, ValueError, TypeError):
            continue

    epgs = [by_start[t] for t in sorted(by_start)]
    if rows and not epgs:
        raise ValueError('no valid programmes')
    for current, following in zip(epgs, epgs[1:]):
        current['endtime'] = following['starttime']
    if epgs:
        tomorrow = epgs[-1]['starttime'].date() + datetime.timedelta(days=1)
        epgs[-1]['endtime'] = datetime.datetime.combine(tomorrow, datetime.time.min)
    return epgs


async def get_epgs_epgpw(channel):
    channel_id, upstream = channel['id'], channel['id0']
    url = f'https://epg.pw/api/epg.json?channel_id={upstream}&timezone=QXNpYS9UYWlwZWk='
    started = time.monotonic()
    status = None
    stage = 'request'
    try:
        async with httpx.AsyncClient(timeout=EPGPW_TIMEOUT) as client:
            res = await client.get(url)
        status = res.status_code
        res.raise_for_status()
        stage = 'JSON'
        payload = res.json()
        stage = 'epg_list missing' if isinstance(payload, dict) else 'invalid payload'
        rows = payload['epg_list']
        stage = f'epg_list type={type(rows).__name__}'
        epgs = _parse_epgpw(rows, channel_id)
        skipped = len(rows) - len(epgs)
        return dict(success=1, epgs=epgs, partial=bool(skipped), ban=0,
                    msg=f'skipped={skipped}' if skipped else '')
    except Exception as exc:
        retryable = (isinstance(exc, httpx.TransportError)
                     or status in (408, 429) or (status is not None and 500 <= status < 600))
        msg = (f'spider-{channel_id} id0={upstream} {type(exc).__name__} '
               f'{stage} status={status} elapsed={time.monotonic() - started:.3f}s')
        return dict(success=0, epgs=[], msg=msg, retryable=retryable, ban=0)
